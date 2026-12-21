// SPDX-License-Identifier: AGPL-3.0-or-later
//! Ringstraße und Franz-Josefs-Kai. Sämtliche Kartendaten liegen in Weltmetern vor.
use crate::{
    assets,
    mesh::{ASPHALT, GLASS, Mesh, PAVING, xyz},
    model::Model,
    route::Route,
};
use anyhow::{Result, ensure};
use glam::{Mat4, Vec2, Vec3};
use serde::Deserialize;
use std::sync::OnceLock;

mod haus;
mod strasse;

type Surface = Vec<[Vec2; 3]>;

#[derive(Deserialize)]
struct City {
    replaced: Vec<usize>,
    fronts: Vec<(usize, usize, f32)>,
    lights: Vec<[Vec2; 2]>,
    benches: Vec<[Vec2; 2]>,
    lanes: Vec<[Vec2; 2]>,
    signals: Vec<(Vec2, Vec2, i8)>,
    paving: Surface,
    rails: Surface,
    parking: Surface,
    grass: Surface,
    water: Surface,
    bank: Vec<[Vec2; 2]>,
    zebra: Surface,
    // Höhe, Kronenradius, Stammradius, Abstand zum nächstgelegenen Gleis.
    trees: Vec<[f32; 4]>,
}

#[derive(Deserialize)]
struct Landmark {
    file: Model,
}

// Die vermessenen Fassaden ragen teilweise über den Kartengrundriss hinaus.
// 24 Stützgeraden bilden eine konvexe Hülle, die sich bei jedem Schwenk
// günstig gegen die Sichtlinie vom Wagen zur Kamera schneiden lässt.
struct Hull([(Vec2, f32); 24]);
impl Hull {
    fn new(model: &Model) -> Self {
        Self(std::array::from_fn(|i| {
            let n = Vec2::from_angle(std::f32::consts::TAU * i as f32 / 24.);
            let extent = model
                .vertices
                .iter()
                .map(|v| {
                    let [x, _, z] = v.position;
                    n.dot(Vec2::new(x, z))
                })
                .fold(f32::NEG_INFINITY, f32::max);
            (n, extent + 1.25)
        }))
    }
    fn reach(&self, origin: Vec2, ray: Vec2) -> f32 {
        let (mut enter, mut exit) = (0f32, 1f32);
        for &(n, extent) in &self.0 {
            let k = n.dot(ray);
            let d = extent - n.dot(origin);
            if k < 0. {
                enter = enter.max(d / k);
            } else if k > 0. {
                exit = exit.min(d / k);
            } else if d < 0. {
                return 1.;
            }
            if enter >= exit {
                return 1.;
            }
        }
        // Ein weiter Innenhof kann Teil der konvexen Hülle sein.
        if enter > 0. { enter } else { 1. }
    }
}
pub(crate) fn camera_limit(target: Vec2, desired: Vec2) -> f32 {
    scene()
        .expect("Geprüfte Stadt")
        .hulls
        .iter()
        .map(|h| h.reach(target, desired - target))
        .fold(1., f32::min)
}

struct Scene {
    landmarks: Vec<Landmark>,
    hulls: Vec<Hull>,
    city: City,
    style: haus::Style,
    bench: Model,
    lamp: Model,
    details: Model,
    crowns: Vec<Model>,
    compact: Vec<Model>,
    trunk: Model,
    small_trunk: Model,
}

impl Scene {
    fn load() -> Result<Self> {
        let city: City = assets::load_json("wien/stadt.json")?;
        ensure!(
            !city.trees.is_empty()
                && city
                    .trees
                    .iter()
                    .all(|tree| tree.iter().all(|&x| x.is_finite() && x > 0.)),
            "Ungültige Baummaße"
        );
        let crowns = (1..=8)
            .map(|id| Model::load(&format!("wien/krone-{id}.mesh")))
            .collect::<Result<_>>()?;
        let compact = (1..=4)
            .map(|id| Model::load(&format!("wien/krone-{id}-kompakt.mesh")))
            .collect::<Result<_>>()?;
        let landmarks: Vec<Landmark> = assets::load_json("wien/denkmaeler.json")?;
        Ok(Self {
            hulls: landmarks.iter().map(|l| Hull::new(&l.file)).collect(),
            landmarks,
            city,
            style: haus::Style::load()?,
            bench: Model::load("wien/bank-kompakt.mesh")?,
            lamp: Model::load("wien/laterne.mesh")?,
            details: Model::load("wien/platz-und-kai.mesh")?,
            crowns,
            compact,
            trunk: Model::load("wien/stamm.mesh")?,
            small_trunk: Model::load("wien/stamm-kompakt.mesh")?,
        })
    }

    fn trees(&self, m: &mut Mesh, route: &Route, tablet: bool) {
        for (&root, &[h, r, t, d]) in route.trees.iter().zip(&self.city.trees) {
            let seed = root.x * 1.53 + root.y * 0.91;
            let turn = Mat4::from_rotation_y(seed);
            let base = (h * 0.4).clamp(1.95, 4.2);
            let tall = h - base;
            let far = |m: &mut Mesh| {
                let p = xyz(root, base);
                let top = Vec3::Y * tall;
                let axis = Vec2::from_angle(seed);
                for f in [axis, axis.perp()] {
                    let x = xyz(f * r, 0.);
                    m.leaf_card(p - x, p + x, p + x + top, p - x + top, 0x087d9949);
                    let a = xyz(root - f * t, 0.);
                    let b = xyz(root + f * t, 0.);
                    let fork = Vec3::Y * (base + tall * 0.4);
                    m.quad(a, b, b + fork, a + fork, 0x12504134);
                }
            };
            if d > if tablet { 28. } else { 51. } {
                far(m);
                continue;
            }
            m.with_lod(
                |m| {
                    let (trunk, crowns) = if tablet || d > 14. {
                        (&self.small_trunk, &self.compact)
                    } else {
                        (&self.trunk, &self.crowns)
                    };
                    trunk.place(
                        m,
                        Mat4::from_translation(xyz(root, 0.))
                            * turn
                            * Mat4::from_scale(Vec3::new(t, base + tall * 0.205, t)),
                    );
                    let crown = &crowns[(seed.abs() * 17.) as usize % crowns.len()];
                    crown.place(
                        m,
                        Mat4::from_translation(xyz(root, base))
                            * turn
                            * Mat4::from_scale(Vec3::new(r, tall, r)),
                    );
                },
                far,
            );
        }
    }
}

fn scene() -> Result<&'static Scene> {
    static DATA: OnceLock<Result<Scene, String>> = OnceLock::new();
    DATA.get_or_init(|| Scene::load().map_err(|e| format!("{e:#}")))
        .as_ref()
        .map_err(|e| anyhow::anyhow!("{e}"))
}

pub fn validate() -> Result<()> {
    scene()?;
    Ok(())
}

fn paint(m: &mut Mesh, tris: &Surface, level: f32, color: u32) {
    for &tri in tris {
        let [a, b, c] = tri.map(|p| xyz(p, level));
        m.tri(a, b, c, color);
    }
}

fn terrain(m: &mut Mesh, r: &Route, city: &City) {
    paint(m, &r.road, -0.025, ASPHALT | 0x777777);
    paint(m, &city.parking, -0.025, PAVING | 0x9c9b96);
    paint(m, &city.rails, -0.025, 0x10767470);
    paint(m, &city.paving, -0.018, PAVING | 0xe9e5dd);
    paint(m, &city.grass, -0.018, 0x07778c52);
    paint(m, &city.zebra, 0., 0xe9e7db);
    paint(m, &city.water, -1.32, GLASS | 0x406d72);
    strasse::railing(m, &city.bank);
    strasse::lights(m, &city.signals);
    for &[a, b] in &city.lanes {
        let x = (b - a).normalize_or_zero().perp() * 0.066;
        m.quad(
            xyz(a - x, -0.004),
            xyz(b - x, -0.004),
            xyz(b + x, -0.004),
            xyz(a + x, -0.004),
            0xe2dfd2,
        );
    }
    for &[a, b] in &r.curbs {
        let x = (b - a).normalize_or_zero().perp() * 0.13;
        m.quad(
            xyz(a - x, 0.),
            xyz(b - x, 0.),
            xyz(b + x, 0.),
            xyz(a + x, 0.),
            0x0fbdb6a8,
        );
    }
}

pub fn build(m: &mut Mesh, r: &Route, tablet: bool) {
    let scene = scene().expect("Stadt Wien");
    terrain(m, r, &scene.city);
    scene.style.build(m, r, &scene.city, tablet);
    for (model, items) in [
        (&scene.bench, &scene.city.benches),
        (&scene.lamp, &scene.city.lights),
    ] {
        for &[origin, axis] in items {
            let pose = Mat4::from_translation(xyz(origin, 0.))
                * Mat4::from_rotation_y(-axis.y.atan2(axis.x));
            model.place(m, pose);
        }
    }
    for landmark in &scene.landmarks {
        m.vertices.extend_from_slice(&landmark.file.vertices);
    }
    m.vertices.extend_from_slice(&scene.details.vertices);
    scene.trees(m, r, tablet);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stadt_steht_auf_beiden_grafikprofilen() {
        validate().unwrap();
        let route = Route::load().unwrap();
        for tablet in [true, false] {
            let mut mesh = Mesh::default();
            build(&mut mesh, &route, tablet);
            assert!(mesh.lod_pairs.len() > 350);
            assert!(mesh.vertices.iter().all(|v| {
                v.position
                    .iter()
                    .chain(&v.normal)
                    .chain(&v.uv)
                    .all(|n| n.is_finite())
            }));
            assert!(
                mesh.vertices
                    .iter()
                    .any(|v| v.position[1] > 89. && v.position[0] < -800.)
            );
            eprintln!(
                "Stadt, Tablet = {tablet}, {} Dreiecke, {} MiB",
                mesh.vertices.len() / 3,
                std::mem::size_of_val(mesh.vertices.as_slice()) / 1048576
            );
        }
    }
}
