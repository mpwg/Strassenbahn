// SPDX-License-Identifier: AGPL-3.0-or-later
#[cfg(target_os = "android")]
use super::android::Window;
use super::{Hud, Play};
#[cfg(any(target_os = "android", target_os = "macos"))]
use crate::render;
use crate::render::{Details, FrameBudget, Gpu, Quality, Renderer};
use anyhow::Result;
use std::sync::Arc;
#[cfg(target_os = "macos")]
use std::time::Instant;
#[cfg(not(target_os = "android"))]
use winit::{event_loop::ActiveEventLoop, window::Window};
pub(super) struct Screen {
    pub(super) window: Arc<Window>,
    budget: FrameBudget,
    #[cfg(target_os = "android")]
    tablet: render::TabletBudget,
    #[cfg(target_os = "macos")]
    metal: render::MetalBudget,
    hud: Hud,
    instance: wgpu::Instance,
    surface: wgpu::Surface<'static>,
    pub(super) gfx: Renderer,
    config: wgpu::SurfaceConfiguration,
    #[cfg(not(target_os = "android"))]
    pub(super) focused: bool,
}
impl Screen {
    #[cfg(target_os = "android")]
    fn frame_budget(_: &Window) -> FrameBudget {
        FrameBudget::new(None)
    }

    #[cfg(not(target_os = "android"))]
    fn frame_budget(window: &Window) -> FrameBudget {
        FrameBudget::new(
            window
                .current_monitor()
                .and_then(|m| m.refresh_rate_millihertz()),
        )
    }

    #[cfg(not(target_os = "android"))]
    pub(super) fn new(events: &ActiveEventLoop, play: &mut Play, fullscreen: bool) -> Result<Self> {
        let attrs = Window::default_attributes()
            .with_fullscreen(fullscreen.then_some(winit::window::Fullscreen::Borderless(None)))
            .with_title("Straßenbahn   ·   Wien")
            .with_inner_size(winit::dpi::LogicalSize::new(1280, 720));
        Self::from_window(events.create_window(attrs)?, play)
    }

    pub(super) fn from_window(window: Window, play: &mut Play) -> Result<Self> {
        let window = Arc::new(window);
        // Vulkan-Erweiterungen müssen beim Erstellen des Geräts feststehen.
        // Die eigentliche Rekonstruktion bleibt bis zur Auswahl ausgeschaltet.
        let instance = Gpu::new(true);
        let surface = instance.instance.create_surface(Arc::clone(&window))?;
        let size = window.inner_size();
        let gfx = Renderer::for_window(
            &instance,
            &surface,
            [size.width.max(1), size.height.max(1)],
            &play.route,
            play.quality,
            false,
            Details::default(),
        )?;
        play.quality = Some(gfx.quality);
        let hud = Hud::new(&gfx.device, gfx.format);
        let config = wgpu::SurfaceConfiguration {
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
            format: gfx.format,
            width: size.width,
            height: size.height,
            color_space: wgpu::SurfaceColorSpace::Auto,
            present_mode: wgpu::PresentMode::Fifo,
            // Das zusätzliche Präsentationsbild gleicht kurze CPU-Spitzen am 120-Hz-Display aus.
            desired_maximum_frame_latency: if gfx.quality == Quality::Ultra { 3 } else { 2 },
            alpha_mode: wgpu::CompositeAlphaMode::Auto,
            view_formats: vec![],
        };
        if size.width > 0 && size.height > 0 {
            surface.configure(&gfx.device, &config);
        }
        Ok(Self {
            hud,
            budget: Self::frame_budget(&window),
            #[cfg(target_os = "android")]
            tablet: Default::default(),
            #[cfg(target_os = "macos")]
            metal: Default::default(),
            window,
            instance: instance.instance,
            surface,
            gfx,
            config,
            #[cfg(not(target_os = "android"))]
            focused: true,
        })
    }

    pub(super) fn observe(&mut self, play: &mut Play, elapsed: f32) {
        #[cfg(target_os = "android")]
        if self.gfx.quality == Quality::Tablet {
            if !play.keys.paused && !play.game.finished {
                let distance = self.tablet.observe(elapsed);
                self.gfx.detail_radius = self.tablet.detail_radius;
                {
                    self.gfx.set_view_distance(distance);
                }
            }
            return;
        }
        #[cfg(target_os = "macos")]
        if self.gfx.quality == Quality::Ultra {
            if !play.keys.paused
                && !play.game.finished
                && let Some(level) = self.metal.ultra(elapsed)
            {
                self.gfx.adapt_ultra(Details::default(), 1., level);
                println!("Ultra · Stufe {level} · {:?}", self.gfx.internal_size());
            }
            return;
        }
        if !play.keys.paused && !play.game.finished && !self.gfx.dlss_active() {
            #[cfg(target_os = "macos")]
            if self.gfx.quality == Quality::Hoch {
                if let Some(level) = self.metal.observe(elapsed) {
                    self.gfx.set_rays(level == 0);
                    let scale = [1., 1., 0.75, 0.7, 0.5][level as usize];
                    self.gfx.scale_world(scale, level == 2);
                    println!(
                        "Metal Auto · Stufe {level} · {:?} · RT {} · MetalFX {}",
                        self.gfx.internal_size(),
                        self.gfx.tracing(),
                        self.gfx.temporal_active()
                    );
                }
            } else if let Some(scale) = self.budget.observe(elapsed) {
                self.gfx.rescale(scale);
            }
            #[cfg(not(target_os = "macos"))]
            if let Some(scale) = self.budget.observe(elapsed) {
                self.gfx.rescale(scale);
            }
        }
    }

    pub(super) fn render(&mut self, play: &Play) -> Result<bool> {
        let size = self.window.inner_size();
        if size.width == 0 || size.height == 0 {
            return Ok(false);
        }
        let resized = size.width != self.config.width || size.height != self.config.height;
        if resized {
            self.config.width = size.width;
            self.config.height = size.height;
            self.gfx.resize(size.into());
            self.surface.configure(&self.gfx.device, &self.config);
        }
        let q = play.quality.unwrap_or(self.gfx.quality);
        if q != self.gfx.quality {
            self.gfx
                .apply_graphics(&play.route, q, false, Details::default());
            self.config.desired_maximum_frame_latency = if q == Quality::Ultra { 3 } else { 2 };
            self.surface.configure(&self.gfx.device, &self.config);
            self.budget = Self::frame_budget(&self.window);
            #[cfg(target_os = "macos")]
            {
                self.metal = Default::default();
            }
            #[cfg(target_os = "android")]
            {
                self.tablet = Default::default();
            }
        }
        let frame = match self.surface.get_current_texture() {
            wgpu::CurrentSurfaceTexture::Success(frame)
            | wgpu::CurrentSurfaceTexture::Suboptimal(frame) => frame,
            wgpu::CurrentSurfaceTexture::Lost => {
                self.surface = self.instance.create_surface(Arc::clone(&self.window))?;
                self.surface.configure(&self.gfx.device, &self.config);
                return Ok(false);
            }
            wgpu::CurrentSurfaceTexture::Outdated => {
                self.surface.configure(&self.gfx.device, &self.config);
                return Ok(false);
            }
            wgpu::CurrentSurfaceTexture::Timeout | wgpu::CurrentSurfaceTexture::Occluded => {
                return Ok(false);
            }
            wgpu::CurrentSurfaceTexture::Validation => anyhow::bail!("Ungültige Fensterausgabe"),
        };
        #[cfg(target_os = "macos")]
        let start = Instant::now();
        let encoder = play.draw(
            &mut self.gfx,
            &mut self.hud,
            &frame.texture.create_view(&Default::default()),
        );
        self.gfx.queue.submit([encoder.finish()]);
        #[cfg(target_os = "macos")]
        if self.metal.sample_due() && !play.keys.paused && !play.game.finished {
            self.gfx.device.poll(wgpu::PollType::wait_indefinitely())?;
            self.metal.sample(start.elapsed().as_secs_f32());
        }
        #[cfg(not(target_os = "android"))]
        self.window.pre_present_notify();
        self.gfx.queue.present(frame);
        Ok(true)
    }
}
