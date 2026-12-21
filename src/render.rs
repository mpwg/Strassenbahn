// SPDX-License-Identifier: AGPL-3.0-or-later
mod materials;
mod passes;
mod quality;
#[cfg(any(test, target_os = "android"))]
mod tablet;
#[cfg(target_os = "android")]
pub use tablet::TabletBudget;
#[cfg(test)]
pub use tablet::target_fps;
mod targets;
#[path = "render/portable.rs"]
mod upscale;
use passes::{Passes, attachment, depth};
pub(super) use quality::Effects;
#[cfg(target_os = "macos")]
pub use quality::MetalBudget;
pub use quality::{Details, Distance, FrameBudget, Quality, Reflections, Shadows};
use targets::Targets;
pub use upscale::Gpu;
use upscale::Upscaler;
mod visibility;
use crate::{
    game::StopZone,
    mesh::{Mesh, Vertex},
    route::Route,
};
use anyhow::{Context, Result};
use glam::{Mat4, Vec3};
use wgpu::{util::DeviceExt, *};

const HDR: TextureFormat = TextureFormat::Rgba16Float;
const DEPTH: TextureFormat = TextureFormat::Depth32Float;
type SceneUniform = [[f32; 4]; 33];

pub struct View {
    pub eye: Vec3,
    pub target: Vec3,
    pub fov: f32,
}

impl View {
    fn projection(&self, aspect: f32, distance: u32, reverse_depth: bool) -> (Vec3, Mat4) {
        let axis = (self.target - self.eye).normalize();
        // Umgekehrte Tiefenwerte erhalten auch in der Ferne den Abstand
        // zwischen Fassade, Fensterrahmen und Ladenschrift im Float-Puffer.
        let (near, far) = if reverse_depth {
            (distance as f32, 0.12)
        } else {
            (0.12, distance as f32)
        };
        let relative = glam::camera::rh::proj::directx::perspective(self.fov, aspect, near, far)
            * glam::camera::rh::view::look_to_mat4(Vec3::ZERO, axis, Vec3::Y);
        (axis, relative)
    }

    #[cfg(target_os = "android")]
    fn tablet_view(&self, size: [u32; 2], effects: Effects) -> Option<crate::mesh::MeshView> {
        use crate::mesh::{Frustum, MeshView};
        // Verdeckte Objekte können in Schattenkarten und Spiegelungen sichtbar sein.
        if effects.shadow != 0 || effects.mirror != 0 {
            return None;
        }
        let [w, h] = size.map(|n| n as f32);
        let (_, relative) = self.projection(w / h, effects.distance, true);
        Some(MeshView {
            frustum: Frustum::new(relative * Mat4::from_translation(-self.eye)),
            eye: self.eye,
            lod_scale: quality::Platform::current().actor_lod_scale(),
        })
    }
}

struct Batch {
    vertices: Buffer,
    count: u32,
}
impl Batch {
    fn new(device: &Device, mesh: &Mesh) -> Self {
        let vertices = device.create_buffer_init(&util::BufferInitDescriptor {
            label: Some("Geometrie"),
            contents: bytemuck::cast_slice(&mesh.vertices),
            usage: BufferUsages::VERTEX | BufferUsages::COPY_DST,
        });
        Self {
            vertices,
            count: mesh.vertices.len() as u32,
        }
    }
    fn update(&mut self, device: &Device, queue: &Queue, mesh: &Mesh) {
        let data = bytemuck::cast_slice(&mesh.vertices);
        if self.vertices.size() < data.len() as u64 {
            self.vertices = device.create_buffer(&BufferDescriptor {
                label: Some("Bewegliche Objekte"),
                size: (data.len() as u64).next_power_of_two(),
                usage: BufferUsages::VERTEX | BufferUsages::COPY_DST,
                mapped_at_creation: false,
            });
        }
        queue.write_buffer(&self.vertices, 0, data);
        self.count = mesh.vertices.len() as u32;
    }
    fn draw(&self, pass: &mut RenderPass<'_>) {
        if self.count == 0 {
            return;
        }
        pass.set_vertex_buffer(0, self.vertices.slice(..));
        pass.draw(0..self.count, 0..1);
    }
}

struct City {
    vertices: Vec<Buffer>,
    #[cfg(target_os = "android")]
    indices: Vec<Buffer>,
    count: u32,
    page_size: u32,
    blocks: Vec<visibility::Block>,
    #[cfg(target_os = "macos")]
    rays: Option<apple_gpu::Rays>,
}

pub struct Renderer {
    pub device: Device,
    pub queue: Queue,
    pub format: TextureFormat,
    pub size: [u32; 2],
    pub quality: Quality,
    #[cfg(target_os = "macos")]
    ray_tracing: bool,
    pub(super) effects: Effects,
    adapter: Adapter,
    uniform: Buffer,
    pipes: Passes,
    targets: Targets,
    sun: TextureView,
    materials: TextureView,
    lighting: materials::Light,
    pub(super) scene_time: f32,
    city: City,
    pub(super) detail_radius: f32,
    alternate_city: Option<City>,
    objects: Batch,
    pub(crate) frame_mesh: Mesh,
    up: Upscaler,
    dlss_requested: bool,
    previous: Option<(Mat4, Vec3, Vec3)>,
    motion: Motion,
    frame: u32,
}

#[derive(Default)]
struct Motion {
    buffer: Option<Buffer>,
    previous: Vec<Vertex>,
    positions: Vec<[f32; 3]>,
}

impl Motion {
    fn upload(&mut self, device: &Device, queue: &Queue, objects: &Mesh, reset: bool) {
        self.positions.clear();
        // Stabile Eckpunktreihenfolge der beweglichen Objekte nutzen. Bei
        // Türwechseln und wechselnden Fahrgastzahlen fragliche Zuordnungen verwerfen.
        for (i, v) in objects.vertices.iter().enumerate() {
            let old = self.previous.get(i).filter(|old| {
                !reset
                    && v.color == old.color
                    && Vec3::from(v.position).distance_squared(Vec3::from(old.position)) < 3.
            });
            self.positions.push(old.unwrap_or(v).position);
        }
        let bytes = bytemuck::cast_slice(&self.positions);
        if self
            .buffer
            .as_ref()
            .is_none_or(|b| b.size() < bytes.len() as u64)
        {
            self.buffer = Some(device.create_buffer(&BufferDescriptor {
                label: Some("Vorige Positionen"),
                size: (bytes.len() as u64).next_power_of_two().max(16),
                usage: BufferUsages::VERTEX | BufferUsages::COPY_DST,
                mapped_at_creation: false,
            }));
        }
        queue.write_buffer(self.buffer.as_ref().unwrap(), 0, bytes);
        self.previous.clone_from(&objects.vertices);
    }
}
fn extent([width, height]: [u32; 2]) -> Extent3d {
    Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}
fn texture(
    device: &Device,
    size: [u32; 2],
    format: TextureFormat,
    samples: u32,
    extra: TextureUsages,
) -> Texture {
    device.create_texture(&TextureDescriptor {
        label: None,
        size: extent(size),
        mip_level_count: 1,
        sample_count: samples,
        dimension: TextureDimension::D2,
        format,
        usage: TextureUsages::RENDER_ATTACHMENT | extra,
        view_formats: &[],
    })
}

fn descriptor() -> InstanceDescriptor {
    InstanceDescriptor {
        backends: if cfg!(target_os = "macos") {
            Backends::METAL
        } else {
            Backends::VULKAN
        },
        ..InstanceDescriptor::new_without_display_handle()
    }
}
fn city_mesh(route: &Route, quality: Quality) -> Mesh {
    use super::world::{self, CityDetail};
    match quality.city_detail(quality::Platform::current()) {
        CityDetail::Light => world::city_light(route),
        CityDetail::Full => world::city(route),
        detail => world::build(route, detail),
    }
}

#[cfg(target_os = "macos")]
fn ray_vertices(mesh: &Mesh) -> Vec<[u32; 4]> {
    mesh.vertices
        .as_chunks::<3>()
        .0
        .iter()
        .filter(|face| {
            !matches!(face[0].color >> 24, 2 | 3 | 7 | 16)
                && face.iter().any(|v| v.position[1] > 0.03)
        })
        .flat_map(|face| {
            face.iter().map(|v| {
                [
                    v.position[0].to_bits(),
                    v.position[1].to_bits(),
                    v.position[2].to_bits(),
                    v.color,
                ]
            })
        })
        .collect()
}

fn city_buffers(device: &Device, _queue: &Queue, mesh: &Mesh, _rays: bool) -> City {
    let (order, blocks) = visibility::partition(mesh);
    // Die Bereiche der Stadtblöcke beziehen sich auf die ursprüngliche
    // Dreiecksfolge, auch wenn auf Android mehrere Ecken einen Vertex teilen.
    let budget = device.limits().max_buffer_size.min(32 * 1024 * 1024);
    let page_size = (budget / size_of::<[Vertex; 3]>() as u64) as u32 * 3;
    #[cfg(target_os = "android")]
    let page_size = page_size.min(visibility::INDEX_PAGE_SIZE);
    #[cfg(target_os = "android")]
    let (mut indices, mut local) = (Vec::new(), Vec::new());
    let mut vertices = Vec::new();
    let mut ordered = Vec::with_capacity(order.len().min(page_size as usize));
    for page in order.chunks(page_size as usize) {
        ordered.clear();
        ordered.extend(page.iter().map(|&index| mesh.vertices[index as usize]));
        #[cfg(target_os = "android")]
        {
            visibility::index_page(&mut ordered, &mut local);
            indices.push(device.create_buffer_init(&util::BufferInitDescriptor {
                label: Some("Stadtblöcke · Indizes"),
                contents: bytemuck::cast_slice(&local),
                usage: BufferUsages::INDEX,
            }));
        }
        vertices.push(device.create_buffer_init(&util::BufferInitDescriptor {
            label: Some("Stadtblöcke"),
            contents: bytemuck::cast_slice(&ordered),
            usage: BufferUsages::VERTEX,
        }));
    }
    drop(ordered);
    drop(order);
    City {
        vertices,
        #[cfg(target_os = "android")]
        indices,
        count: mesh.vertices.len() as u32,
        page_size,
        blocks,
        #[cfg(target_os = "macos")]
        rays: if _rays {
            apple_gpu::Rays::new(device, _queue, &ray_vertices(mesh))
        } else {
            None
        },
    }
}

fn shadow_map(device: &Device, size: u32) -> TextureView {
    texture(
        device,
        [size.max(1); 2],
        DEPTH,
        1,
        TextureUsages::TEXTURE_BINDING,
    )
    .create_view(&Default::default())
}

impl Renderer {
    #[cfg(not(target_os = "android"))]
    pub fn for_route(
        gpu: &Gpu,
        surface: Option<&Surface<'_>>,
        size: [u32; 2],
        route: &Route,
        quality: Option<Quality>,
    ) -> Result<Self> {
        Self::create(gpu, surface, size, quality, true, Details::default(), |q| {
            city_mesh(route, q)
        })
    }

    pub fn for_window(
        gpu: &Gpu,
        surface: &Surface<'_>,
        size: [u32; 2],
        route: &Route,
        quality: Option<Quality>,
        dlss: bool,
        details: Details,
    ) -> Result<Self> {
        Self::create(gpu, Some(surface), size, quality, dlss, details, |q| {
            city_mesh(route, q)
        })
    }

    fn create<T: std::borrow::Borrow<Mesh>>(
        gpu: &Gpu,
        surface: Option<&Surface<'_>>,
        size: [u32; 2],
        quality: Option<Quality>,
        dlss: bool,
        details: Details,
        make_city: impl FnOnce(Quality) -> T,
    ) -> Result<Self> {
        let adapter = pollster::block_on(gpu.instance.request_adapter(&RequestAdapterOptions {
            compatible_surface: surface,
            power_preference: PowerPreference::HighPerformance,
            ..Default::default()
        }))
        .context("Kein passendes Grafikgerät gefunden")?;
        let info = adapter.get_info();
        let quality = quality.unwrap_or_else(|| {
            if cfg!(target_os = "macos") && info.name == "Apple M4 Pro" && surface.is_some() {
                Quality::Ultra
            } else {
                Quality::automatic(info.device_type)
            }
        });
        let format = match surface {
            None => TextureFormat::Rgba8Unorm,
            Some(s) => s
                .get_capabilities(&adapter)
                .formats
                .into_iter()
                .find(|f| matches!(f, TextureFormat::Bgra8Unorm | TextureFormat::Rgba8Unorm))
                .context("Kein 8-Bit-Fensterformat")?,
        };
        let (device, queue, mut up) = gpu.device(&adapter)?;
        let dlss_requested = quality == Quality::Hoch && dlss;
        up.configure(&device, &queue, size, dlss_requested);
        let uniform = device.create_buffer(&BufferDescriptor {
            label: Some("Kamera und Licht"),
            size: size_of::<SceneUniform>() as u64,
            usage: BufferUsages::UNIFORM | BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let effects = details.resolve(quality);
        let sun = shadow_map(&device, effects.shadow);
        let resolution = up.resolution();
        let active = resolution.is_some();
        let lighting = materials::Light::load()?;
        let materials = materials::upload(&device, &queue)?;
        let pipes = Passes::new(
            &device, format, quality, effects, &uniform, active, &materials,
        );
        let targets = Targets::new(
            &device,
            &pipes,
            &uniform,
            &sun,
            effects,
            size,
            resolution.unwrap_or_else(|| quality.internal(size)),
        );
        let city = city_buffers(
            &device,
            &queue,
            make_city(quality).borrow(),
            surface.is_some() && quality != Quality::Tablet,
        );
        let objects = Batch::new(&device, &Mesh::default());
        println!(
            "Straßenbahn · {} · {:?} · {quality:?} · {} × {} → {} × {} · {} · {} Dreiecke",
            info.name,
            info.backend,
            targets.internal[0],
            targets.internal[1],
            size[0],
            size[1],
            if active { "DLSS Quality" } else { "Standard" },
            city.count / 3
        );
        Ok(Self {
            #[cfg(target_os = "macos")]
            ray_tracing: city.rays.is_some() && quality.reflect() && effects.mirror > 0,
            device,
            queue,
            format,
            size,
            quality,
            effects,
            adapter,
            uniform,
            pipes,
            targets,
            sun,
            materials,
            lighting,
            scene_time: 0.,
            city,
            detail_radius: 120.,
            alternate_city: None,
            objects,
            frame_mesh: Mesh::default(),
            up,
            dlss_requested,
            previous: None,
            motion: Motion::default(),
            frame: 0,
        })
    }

    pub fn tracing(&self) -> bool {
        #[cfg(target_os = "macos")]
        {
            self.ray_tracing && self.pipes.mirror.is_some()
        }
        #[cfg(not(target_os = "macos"))]
        {
            false
        }
    }

    #[cfg(target_os = "macos")]
    pub fn set_rays(&mut self, enable: bool) {
        self.ray_tracing =
            enable && self.quality.reflect() && self.effects.mirror > 0 && self.city.rays.is_some();
    }

    #[cfg(all(test, target_os = "macos"))]
    pub fn enable_rays(&mut self, route: &Route) {
        if self.city.rays.is_none() {
            self.city.rays = apple_gpu::Rays::new(
                &self.device,
                &self.queue,
                &ray_vertices(&city_mesh(route, self.quality)),
            );
        }
        self.ray_tracing = self.city.rays.is_some();
    }
    pub fn temporal_active(&self) -> bool {
        self.up.resolution().is_some()
    }
    pub fn dlss_active(&self) -> bool {
        !cfg!(target_os = "macos") && self.temporal_active()
    }

    pub fn dlss_available(&self) -> bool {
        // Bei einer fehlgeschlagenen Aktivierung erst nach einer Änderung erneut anbieten.
        self.up.available(self.size) && (!self.dlss_requested || self.dlss_active())
    }

    pub fn internal_size(&self) -> [u32; 2] {
        self.targets.internal
    }

    #[cfg(target_os = "android")]
    pub fn actor_view(&self, view: &View) -> Option<crate::mesh::MeshView> {
        if self.quality == Quality::Tablet {
            view.tablet_view(self.internal_size(), self.effects)
        } else {
            None
        }
    }

    pub fn replace_city(&mut self, route: &Route) {
        self.alternate_city = None;
        self.city = city_buffers(
            &self.device,
            &self.queue,
            &city_mesh(route, self.quality),
            self.quality != Quality::Tablet,
        );
        #[cfg(target_os = "macos")]
        self.set_rays(true);
    }

    pub fn apply_graphics(
        &mut self,
        route: &Route,
        quality: Quality,
        dlss: bool,
        details: Details,
    ) {
        let platform = quality::Platform::current();
        if quality.city_detail(platform) != self.quality.city_detail(platform) {
            if let Some(alternate) = &mut self.alternate_city {
                std::mem::swap(&mut self.city, alternate);
            } else {
                let next = city_buffers(
                    &self.device,
                    &self.queue,
                    &city_mesh(route, quality),
                    quality != Quality::Tablet,
                );
                let old = std::mem::replace(&mut self.city, next);
                if Quality::automatic(self.adapter.get_info().device_type) == Quality::Hoch {
                    self.alternate_city = Some(old);
                }
            }
        }
        self.configure(self.size, quality, dlss, details.resolve(quality));
        #[cfg(target_os = "macos")]
        self.set_rays(true);
    }

    pub fn resize(&mut self, size: [u32; 2]) {
        self.configure(size, self.quality, self.dlss_requested, self.effects);
    }

    fn configure(&mut self, size: [u32; 2], quality: Quality, dlss: bool, effects: Effects) {
        let resized = self.size != size;
        let profile_changed = self.quality != quality;
        let requested = quality == Quality::Hoch && dlss;
        if resized
            || requested != self.dlss_requested
            || (cfg!(target_os = "macos") && profile_changed)
        {
            self.size = size;
            self.dlss_requested = requested;
            self.up
                .configure(&self.device, &self.queue, size, requested);
        }
        let before = std::mem::replace(&mut self.effects, effects);
        self.quality = quality;
        if before.shadow != effects.shadow {
            self.sun = shadow_map(&self.device, effects.shadow);
        }
        let resolution = self.up.resolution();
        let active = resolution.is_some();
        let temporal_changed = self.pipes.moving.is_some() != active;
        let rebuild_pipes = profile_changed
            || temporal_changed
            || (self.pipes.mobile && (before.shadow == 0) != (effects.shadow == 0))
            || (!active && before.samples != effects.samples)
            || (before.mirror == 0) != (effects.mirror == 0);
        if rebuild_pipes {
            self.pipes = Passes::new(
                &self.device,
                self.format,
                quality,
                effects,
                &self.uniform,
                active,
                &self.materials,
            );
        }
        if resized || rebuild_pipes || before != effects {
            self.previous = None;
        }
        // Sichtweite und Schattenfilter stecken in den Kameradaten. Bei
        // Detailänderungen die dynamisch gewählte Auflösung beibehalten.
        if resized
            || profile_changed
            || temporal_changed
            || resolution.is_some_and(|r| r != self.targets.internal)
        {
            self.rebuild_targets(resolution.unwrap_or_else(|| quality.internal(size)));
        } else if rebuild_pipes
            || before.shadow != effects.shadow
            || before.mirror != effects.mirror
        {
            self.rebuild_targets(self.targets.internal);
        }
    }

    // Projektion und Nebel lesen den Wert pro Bild. Kein Umbau der Renderziele.
    #[cfg(target_os = "android")]
    pub fn set_view_distance(&mut self, metres: u32) {
        self.effects.distance = metres;
    }

    #[cfg(target_os = "android")]
    pub fn view_distance(&self) -> u32 {
        self.effects.distance
    }

    #[cfg(target_os = "macos")]
    pub fn adapt_ultra(&mut self, details: Details, limit: f32, level: u8) {
        let mut fx = details.resolve(Quality::Ultra);
        // Weniger Strahlen, bevor die gesamte Szene an Schärfe verliert.
        if level >= 1 && fx.mirror != 0 {
            fx.mirror = 4;
        }
        fx.particles &= level < 4;
        fx.relief &= level < 4;
        fx.models &= level < 5;
        let changed = self.effects.mirror != fx.mirror;
        self.effects = fx;
        let scale = limit.min([1., 1., 0.83, 0.74, 0.62, 0.5][level as usize]);
        let before = self.targets.internal;
        self.rescale(scale);
        if changed && before == self.targets.internal {
            self.rebuild_targets(before);
        }
    }
    pub fn rescale(&mut self, factor: f32) {
        self.scale_world(factor, false);
    }

    pub fn scale_world(&mut self, factor: f32, temporal: bool) {
        #[cfg(not(target_os = "macos"))]
        let _ = temporal;
        if self.dlss_active() {
            return;
        }
        let internal = self
            .quality
            .internal(self.size)
            .map(|n| ((n as f32 * factor).round() as u32).max(1));
        #[cfg(target_os = "macos")]
        {
            let use_fx = temporal && self.quality.reflect() && (0.5..1.).contains(&factor);
            if use_fx != self.up.metal.is_some() || (use_fx && internal != self.targets.internal) {
                self.up.metal = if use_fx {
                    apple_gpu::Temporal::new(&self.device, &self.queue, internal, self.size)
                } else {
                    None
                };
                self.previous = None;
                self.configure(self.size, self.quality, self.dlss_requested, self.effects);
            }
        }
        if internal != self.targets.internal {
            self.rebuild_targets(internal);
        }
    }

    fn rebuild_targets(&mut self, internal: [u32; 2]) {
        self.targets = Targets::new(
            &self.device,
            &self.pipes,
            &self.uniform,
            &self.sun,
            self.effects,
            self.size,
            internal,
        );
    }

    fn geometry(&self, pass: &mut RenderPass<'_>, vp: Mat4, view: &View, main: bool) {
        let eye = view.eye;
        let target = (main && eye.y > 3.).then_some(view.target);
        let mut current = None;
        // Mittel und Hoch verwenden bei gemeinsamem Puffer immer die Nahmodelle.
        let radius = if self.quality == Quality::Tablet {
            self.detail_radius
        } else {
            f32::INFINITY
        };
        for span in visibility::visible_ranges(&self.city.blocks, vp, eye, radius, target) {
            for (page, range) in visibility::pages(span, self.city.page_size) {
                if current != Some(page) {
                    pass.set_vertex_buffer(0, self.city.vertices[page].slice(..));
                    #[cfg(target_os = "android")]
                    pass.set_index_buffer(self.city.indices[page].slice(..), IndexFormat::Uint16);
                    current = Some(page);
                }
                #[cfg(target_os = "android")]
                pass.draw_indexed(range, 0, 0..1);
                #[cfg(not(target_os = "android"))]
                pass.draw(range, 0..1);
            }
        }
        if main
            && let (Some(p), Some(t), Some(m)) = (
                &self.pipes.moving,
                &self.targets.temporal,
                &self.motion.buffer,
            )
        {
            pass.set_pipeline(p);
            pass.set_bind_group(0, &t.moving, &[]);
            pass.set_vertex_buffer(1, m.slice(..));
        }
        self.objects.draw(pass);
    }

    pub fn draw(
        &mut self,
        output: &TextureView,
        view: View,
        objects: &Mesh,
        marking: Option<(StopZone, bool)>,
    ) -> CommandEncoder {
        self.objects.update(&self.device, &self.queue, objects);
        let mut encoder = self.device.create_command_encoder(&Default::default());
        let [w, h] = self.targets.internal.map(|x| x as f32);
        let jitter = self.up.jitter(self.frame, self.targets.internal);
        self.frame = self.frame.wrapping_add(1);
        // Für Details im Millimeterbereich (Linienanzeige und Halteschild)
        // erst relativ zum Auge rechnen, auch kilometerweit vom Kartenursprung.
        let (axis, relative) = view.projection(w / h, self.effects.distance, self.pipes.mobile);
        // Die Sichtprüfung der Stadtblöcke arbeitet weiter in Weltkoordinaten.
        let vp = relative * Mat4::from_translation(-view.eye);
        let (last, reset) = match self.previous {
            Some((prior, eye, f)) if eye.distance(view.eye) <= 4. && f.dot(axis) >= 0.85 => {
                (prior * Mat4::from_translation(view.eye - eye), false)
            }
            _ => (relative, true),
        };
        self.previous = Some((relative, view.eye, axis));
        if self.targets.temporal.is_some() {
            self.motion
                .upload(&self.device, &self.queue, objects, reset);
        }
        let shift = Vec3::new(2. * jitter[0] / w, -2. * jitter[1] / h, 0.);
        let render_vp = Mat4::from_translation(shift) * relative;
        let sun = self.lighting.sun;
        let focus = view.target.with_y(0.) + Vec3::new(axis.x, 0., axis.z) * 13.;
        let radius = if self.effects.shadow <= 768 { 39. } else { 66. };
        let light = glam::camera::rh::proj::directx::orthographic(
            -radius, radius, -radius, radius, 1., 250.,
        ) * glam::camera::rh::view::look_at_mat4(focus + sun * 116., focus, Vec3::Y);
        // Das Schattenraster bei langsamer Fahrt an festen Weltpixeln ausrichten.
        let unit = 2. / self.effects.shadow.max(1) as f32;
        let offset = (light.w_axis.truncate() / unit).round() * unit - light.w_axis.truncate();
        let light = Mat4::from_translation(offset.with_z(0.)) * light;
        let mut matrix: SceneUniform = [[0.; 4]; 33];
        let field = &self.lighting.bodenschatten;
        matrix[32] = field
            .ursprung
            .extend(field.breite.recip())
            .extend(0.)
            .to_array();
        matrix[0..4].copy_from_slice(&render_vp.to_cols_array_2d());
        matrix[4..8].copy_from_slice(&render_vp.inverse().to_cols_array_2d());
        matrix[8..12].copy_from_slice(&light.to_cols_array_2d());
        matrix[12] = view.eye.extend(1.).to_array();
        matrix[13] = sun
            .extend(f32::from(self.effects.contact_shadows))
            .to_array();
        if let Some((zone, inside)) = marking {
            matrix[14] = [zone.center.x, zone.center.y, zone.forward.x, zone.forward.y];
            matrix[15] = [
                StopZone::HALF_WIDTH,
                StopZone::HALF_LENGTH,
                f32::from(inside),
                0.,
            ];
        }
        matrix[16..20].copy_from_slice(&last.to_cols_array_2d());
        matrix[20] = [w, h, jitter[0], jitter[1]];
        matrix[21] = [
            f32::from(self.effects.mirror != 0),
            f32::from(self.effects.shadow <= 768),
            if self.effects.shadow == 0 {
                0.
            } else {
                unit / 2.
            },
            self.effects.distance as f32,
        ];
        matrix[22..31].copy_from_slice(&self.lighting.uniforms(self.quality == Quality::Ultra));
        matrix[31][3] = self.scene_time;
        if self.effects.relief {
            matrix[30][3] = self.lighting.depth;
            matrix[31] = self.lighting.sway.extend(self.scene_time).to_array();
            for (row, v) in [23, 24, 27]
                .into_iter()
                .zip(self.lighting.fine_relief.to_array())
            {
                matrix[row][3] = v;
            }
        }
        self.queue
            .write_buffer(&self.uniform, 0, bytemuck::cast_slice(&matrix));
        let t = &self.targets;
        if self.effects.shadow != 0 {
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("Sonne"),
                depth_stencil_attachment: depth(&self.sun, true, 1.),
                ..Default::default()
            });
            self.pipes.cast.bind(&mut pass);
            self.geometry(&mut pass, light, &view, false);
        }
        #[cfg(target_os = "macos")]
        if self.ray_tracing && self.pipes.mirror.is_some() {
            if !t.mirror_ready.replace(true) {
                let mut init = self.device.create_command_encoder(&Default::default());
                drop(init.begin_render_pass(&RenderPassDescriptor {
                    color_attachments: &[attachment(&t.mirror, None)],
                    ..Default::default()
                }));
                self.queue.submit([init.finish()]);
            }
            let camera = [
                matrix[4],
                matrix[5],
                matrix[6],
                matrix[7],
                view.eye.extend(self.effects.distance as f32).to_array(),
                matrix[13],
            ];
            self.ray_tracing = self
                .city
                .rays
                .as_mut()
                .is_some_and(|r| r.trace(&t.mirror, &ray_vertices(objects), &camera));
        }
        if let Some(mirror) = &self.pipes.mirror
            && !self.tracing()
        {
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("Spiegelung"),
                color_attachments: &[attachment(&t.mirror, None)],
                depth_stencil_attachment: depth(&t.mirror_depth, false, 1.),
                ..Default::default()
            });
            mirror.bind(&mut pass);
            self.geometry(
                &mut pass,
                vp * Mat4::from_scale(Vec3::new(1., -1., 1.)),
                &view,
                false,
            );
        }
        {
            let target = match &t.multi {
                Some(m) => attachment(m, Some(&t.hdr)),
                None => attachment(&t.hdr, None),
            };
            let colors = [
                target,
                t.temporal
                    .as_ref()
                    .and_then(|dl| attachment(&dl.velocity, None)),
            ];
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("Wien"),
                color_attachments: &colors[..if t.temporal.is_some() { 2 } else { 1 }],
                depth_stencil_attachment: depth(
                    &t.depth,
                    t.temporal.is_some(),
                    if self.pipes.mobile { 0. } else { 1. },
                ),
                ..Default::default()
            });
            pass.set_pipeline(&self.pipes.scene);
            pass.set_bind_group(0, &t.scene, &[]);
            self.geometry(&mut pass, vp, &view, true);
            self.pipes.sky.bind(&mut pass);
            pass.draw(0..3, 0..1);
        }
        let mut finish = &t.finish;
        let mut stable = None;
        if let Some(dl) = &t.temporal
            && self.up.apply(
                &mut encoder,
                &self.adapter,
                [&t.hdr, &t.depth, &dl.velocity, &dl.output],
                jitter,
                reset,
            )
        {
            finish = &dl.finish;
            stable = Some(&dl.bloom);
        }
        if let (Some(bloom), Some((texture, bind))) = (&self.pipes.bloom, &t.highlights) {
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("Lichtschein"),
                color_attachments: &[attachment(texture, None)],
                ..Default::default()
            });
            pass.set_pipeline(bloom);
            pass.set_bind_group(0, stable.unwrap_or(bind), &[]);
            pass.draw(0..3, 0..1);
        }
        {
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("Tonwerte"),
                color_attachments: &[attachment(output, None)],
                ..Default::default()
            });
            pass.set_pipeline(&self.pipes.post);
            pass.set_bind_group(0, finish, &[]);
            pass.draw(0..3, 0..1);
        }
        // Bei einem Upscaler-Fehler zeigt dieses Bild direkt die HDR-Szene.
        // Ab dem nächsten Bild wieder die normale Auflösung und MSAA verwenden.
        if t.temporal.is_some() && stable.is_none() {
            self.configure(self.size, self.quality, self.dlss_requested, self.effects);
        }
        encoder
    }
    #[cfg(not(target_os = "android"))]
    pub fn canvas(&self) -> Texture {
        texture(
            &self.device,
            self.size,
            self.format,
            1,
            TextureUsages::COPY_SRC,
        )
    }

    #[cfg(not(target_os = "android"))]
    pub fn save(&self, mut encoder: CommandEncoder, image: &Texture, path: &str) -> Result<()> {
        let [w, h] = self.size;
        let pitch = (w * 4).next_multiple_of(COPY_BYTES_PER_ROW_ALIGNMENT);
        let buf = self.device.create_buffer(&BufferDescriptor {
            label: None,
            size: u64::from(h) * u64::from(pitch),
            usage: BufferUsages::MAP_READ | BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        encoder.copy_texture_to_buffer(
            image.as_image_copy(),
            TexelCopyBufferInfo {
                buffer: &buf,
                layout: TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(pitch),
                    rows_per_image: None,
                },
            },
            extent(self.size),
        );
        self.queue.submit([encoder.finish()]);
        let (tx, rx) = std::sync::mpsc::channel();
        buf.slice(..).map_async(MapMode::Read, move |r| {
            let _ = tx.send(r);
        });
        self.device.poll(PollType::wait_indefinitely())?;
        rx.recv()??;
        let map = buf.slice(..).get_mapped_range()?;
        let rgba: Vec<u8> = map
            .chunks_exact(pitch as usize)
            .flat_map(|row| &row[..(w * 4) as usize])
            .copied()
            .collect();
        let mut png =
            png::Encoder::new(std::io::BufWriter::new(std::fs::File::create(path)?), w, h);
        png.set_color(png::ColorType::Rgba);
        png.write_header()?.write_image_data(&rgba)?;
        Ok(())
    }
}
