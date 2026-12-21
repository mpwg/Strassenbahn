// SPDX-License-Identifier: AGPL-3.0-or-later
//! Gleisprofile in lokalen Querkoordinaten, Fahrzeuge und Reisende.
use crate::{
    assets,
    game::{Decision, Game},
    mesh::{LIT, Mesh, xyz},
    model::Model,
    rig::{Motion, Rig},
    route::Route,
    tram, wien,
};
use anyhow::{Result, ensure};
use glam::{Mat4, Vec2, Vec3};
use serde::Deserialize;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CityDetail {
    Light,
    Adaptive,
    Compact,
    Full,
}

#[derive(Deserialize)]
struct Block(f32, f32, f32, f32, f32, f32, String);
#[derive(Deserialize)]
struct Profile {
    gauge: f32,
    between: f32,
    wire: f32,
    spacing: usize,
    bands: Vec<(f32, f32, f32, String)>,
    mast: Vec<Block>,
    platform: Vec<Block>,
    furniture: Vec<(Model, f32, f32, f32)>,
}
fn basis(p: Vec3, f: Vec2) -> Mat4 {
    Mat4::from_cols(
        xyz(f.perp(), 0.).extend(0.),
        Vec3::Y.extend(0.),
        xyz(-f, 0.).extend(0.),
        p.extend(1.),
    )
}
fn blocks(m: &mut Mesh, list: &[Block], p: Vec2, f: Vec2) -> Result<()> {
    for Block(x, y, z, w, h, d, c) in list {
        m.cuboid(
            xyz(p + f.perp() * *x - f * *z, *y),
            Vec3::new(*w, *h, *d),
            f.x.atan2(-f.y),
            u32::from_str_radix(c, 16)?,
        );
    }
    Ok(())
}
fn ribbon(m: &mut Mesh, a: Vec2, b: Vec2, w: f32, h: f32, color: u32) {
    let n = (b - a).normalize_or_zero().perp() * w * 0.5;
    m.quad(
        xyz(a - n, h),
        xyz(b - n, h),
        xyz(b + n, h),
        xyz(a + n, h),
        color,
    );
}
type Axis = (Vec2, Vec2);
fn rails(m: &mut Mesh, profile: &Profile, path: &[Axis], shift: f32, branch: bool) -> Result<()> {
    for side in [-1., 1.] {
        for (lo, hi, y, c) in &profile.bands {
            let color = u32::from_str_radix(c, 16)?;
            let at = |&(p, n): &Axis, x: f32| {
                xyz(
                    p + n * (shift + side * (profile.gauge / 2. + x)),
                    *y + if branch { 0.003 } else { 0. },
                )
            };
            for pair in path.windows(2) {
                let [a, b] = [&pair[0], &pair[1]];
                m.quad(at(a, *lo), at(b, *lo), at(b, *hi), at(a, *hi), color);
            }
        }
    }
    for pair in path.windows(2) {
        let [a, b] = [pair[0], pair[1]].map(|(p, n)| p + n * shift);
        ribbon(m, a, b, 0.032, profile.wire, 0x2a2926);
        m.quad(
            xyz(a, profile.wire),
            xyz(b, profile.wire),
            xyz(b, profile.wire + 0.026),
            xyz(a, profile.wire + 0.026),
            0x443630,
        );
    }
    Ok(())
}

pub fn tracks(m: &mut Mesh, r: &Route) -> Result<()> {
    let profile: Profile = assets::load_json("bahn/profil.json")?;
    ensure!(
        profile.spacing > 0 && profile.gauge > 0. && profile.wire > 3.,
        "Ungültiges Profil in bahn/profil.json"
    );
    // Die erste Tangente läuft außerhalb des spielbaren Abschnitts auf der
    // verlängerten Fahrbahn weiter. Bestehende Mastpositionen bleiben erhalten.
    let (a, t) = r.frame(0.);
    let lead = (1..=140).rev().map(|d| (a - d as f32 * t, t.perp()));
    let track = r.route.iter().enumerate().map(|(i, &p)| {
        let delta = r.route[(i + 1).min(r.route.len() - 1)] - r.route[i.saturating_sub(1)];
        (p, delta.normalize().perp())
    });
    let path: Vec<_> = lead.chain(track).collect();
    rails(m, &profile, &path, 0., false)?;
    rails(m, &profile, &path, -profile.between, false)?;
    for &(p, n) in path.iter().step_by(profile.spacing) {
        blocks(m, &profile.mast, p, -n.perp())?;
        let a = p + n * 4.68;
        let b = p - n * 2.7;
        m.quad(
            xyz(a, 6.89),
            xyz(b, 6.12),
            xyz(b, 6.15),
            xyz(a, 6.92),
            0x374242,
        );
    }
    let branches: Vec<Vec<Vec2>> = assets::load_json("bahn/abzweige.json")?;
    ensure!(
        branches.len() == r.switches.len(),
        "Weichen in bahn/abzweige.json fehlen"
    );
    for branch in branches {
        ensure!(
            branch.len() > 2 && branch.windows(2).all(|p| p[0].distance(p[1]) > 0.01),
            "Leeres Gleis in bahn/abzweige.json"
        );
        let path: Vec<_> = branch
            .iter()
            .enumerate()
            .map(|(i, &p)| {
                (
                    p,
                    (branch[(i + 1).min(branch.len() - 1)] - branch[i.saturating_sub(1)])
                        .normalize()
                        .perp(),
                )
            })
            .collect();
        rails(m, &profile, &path, 0., true)?;
    }
    for (&s, name) in r.at.iter().zip(&r.names) {
        let (p, f) = r.frame(s);
        let n = f.perp();
        blocks(m, &profile.platform, p, f)?;
        for (model, x, z, yaw) in &profile.furniture {
            let (p, f) = r.frame(s - *z);
            model.place(
                m,
                basis(xyz(p + f.perp() * *x, 0.218), f) * Mat4::from_rotation_y(*yaw),
            );
        }
        let face = xyz(p + n * 3.39 - f * 1.15, 0.);
        let disk = face + Vec3::Y * 3.35;
        let edge = |i: usize| {
            let a = i as f32 * std::f32::consts::TAU / 32.;
            disk + (xyz(n, 0.) * a.cos() + Vec3::Y * a.sin()) * 0.49
        };
        let depth = xyz(f, 0.) * 0.105;
        for i in 0..32 {
            m.quad(
                edge(i) - depth,
                edge(i + 1) - depth,
                edge(i + 1) + depth,
                edge(i) + depth,
                0xb40d2b,
            );
        }
        let label = name.to_uppercase();
        for side in [1., -1.] {
            let u = xyz(n * side, 0.);
            let normal = xyz(-f * side, 0.);
            let row = |m: &mut Mesh, label: &str, x: f32, y: f32, z: f32, w: f32, c: u32| {
                let k = w / (label.chars().count() * 6) as f32;
                m.text(
                    face + u * (x - w * 0.5) + normal * z + Vec3::Y * (y + 3.5 * k),
                    u * k,
                    -Vec3::Y * k,
                    label,
                    c,
                );
            };
            let center = disk + normal * 0.105;
            // Die rote Einfassung ist ein Ring. Getrennte Flächen vermeiden Tiefenkonflikte.
            for i in 0..32 {
                let outer = edge(i) + normal * 0.105;
                let next = edge(i + 1) + normal * 0.105;
                let a = center.lerp(outer, 0.855);
                let b = center.lerp(next, 0.855);
                m.quad(outer, next, b, a, 0xd7162e);
                m.tri(center, a, b, 0xfffcf4);
            }
            row(m, "HALTE", 0., 3.45, 0.125, 0.63, 0xb40d2b);
            row(m, "STELLE", 0., 3.26, 0.125, 0.68, 0xb40d2b);
            let width = 1.59_f32.min(label.chars().count() as f32 * 0.15);
            if side > 0. {
                row(m, "1", -0.83, 2.56, 0.132, 0.17, 0xffffff);
                row(m, &label, 0.17, 2.56, 0.081, width, 0x192331);
                row(m, "1 PRATER", 0., 2.17, 0.132, 0.7, LIT | 0xfbb33d);
                row(m, "3 MIN", 0., 1.98, 0.132, 0.44, LIT | 0xfbb33d);
            } else {
                row(m, &label, 0., 2.56, 0.081, width, 0x192331);
            }
        }
    }
    Ok(())
}
pub fn build(r: &Route, detail: CityDetail) -> Mesh {
    let mut m = Mesh::default();
    wien::build(&mut m, r, detail != CityDetail::Full);
    tracks(&mut m, r).expect("Geprüftes Streckenpaket");
    m
}
pub fn city(r: &Route) -> Mesh {
    build(r, CityDetail::Full)
}
pub fn city_light(r: &Route) -> Mesh {
    build(r, CityDetail::Light)
}

pub struct StreetLife {
    people: Rig,
    cars: Rig,
    lanes: Vec<[f32; 3]>,
}
impl StreetLife {
    pub fn load() -> Result<Self> {
        let life = Self {
            people: assets::load_json("leben/menschen.json")?,
            cars: assets::load_json("leben/fahrzeuge.json")?,
            lanes: assets::load_json("bahn/spuren.json")?,
        };
        ensure!(
            life.people.styles() > 0 && life.cars.styles() > 0,
            "Leere Figurenpakete"
        );
        Ok(life)
    }
    pub fn draw(&self, m: &mut Mesh, r: &Route, g: &Game, kind: usize, eye: Vec3) {
        // Im Sichtbereich laufen die Figuren erst nach Öffnen der Türen über die Schwelle.
        for (stop, &at) in r.at.iter().enumerate() {
            if (g.s - at).abs() > 146. {
                continue;
            }
            let serving = stop == g.next && g.exchange.is_some();
            let served = stop < g.next || g.finished;
            let doors = tram::doors(kind);
            for (i, &z) in doors.iter().enumerate() {
                let id = stop * 13 + i * 5;
                let (p, f) = if serving {
                    tram::door_frame(r, kind, g.s, i)
                } else {
                    let (p, f) = r.frame(at - z);
                    (p + f.perp() * 1.23, f)
                };
                let n = f.perp();
                let t = g.exchange.unwrap_or(0.);
                let mut person = |j: usize, pos: Vec2, heading: Vec2, walk: Option<f32>| {
                    let base = xyz(pos, 0.20);
                    let range = eye.distance(base);
                    if range > 105. {
                        return;
                    }
                    let pose = Motion {
                        clock: g.clock + j as f32 * 11.,
                        distance: walk,
                        range,
                        ..Motion::default()
                    };
                    self.people.draw(m, basis(base, heading), j, pose);
                };
                let a = ((t - 1.42 - 0.09 * (i % 3) as f32) / 1.33).clamp(0., 1.);
                let stagger = 0.25 + (id % 4) as f32 * 0.19;
                if !served && a < 1. {
                    let to = p + n * 0.03;
                    let from = p + n * (1.12 + stagger * 0.32) - f * stagger;
                    person(
                        id,
                        from.lerp(to, a),
                        (to - from).normalize(),
                        (a > 0.).then_some(1.7 * a),
                    );
                }
                if stop > 0 && (served || serving && t > 0.72) {
                    let u = if served {
                        1.
                    } else {
                        ((t - 0.72) / 1.05).clamp(0., 1.)
                    };
                    let to = p + n * 1.35 + f * 0.84;
                    person(
                        id + 2,
                        p.lerp(to, u),
                        (to - p).normalize(),
                        (u < 1.).then_some(1.55 * u),
                    );
                }
            }
        }
        for (i, &[start, end, offset]) in self.lanes.iter().enumerate() {
            if g.s < start - 140. || g.s > end + 150. {
                continue;
            }
            let length = end - start;
            let count = (length / 34.).ceil() as usize;
            for j in 0..count {
                let travel = g.clock * (7.5 + offset.abs() * 0.16);
                let u = (travel + length * (j as f32 + 0.38) / count as f32) % length;
                let (p, f) = r.frame(start + u);
                let base = xyz(p + f.perp() * offset, -0.023);
                let range = eye.distance(base);
                if range < 120. {
                    self.cars.draw(
                        m,
                        basis(base, f),
                        i * 3 + j,
                        Motion {
                            clock: g.clock,
                            range,
                            distance: Some(travel),
                            ..Motion::default()
                        },
                    );
                }
            }
        }
        for (i, (&at, state)) in r.switches.iter().zip(&g.decisions).enumerate() {
            if (g.s - at).abs() > 130. {
                continue;
            }
            let (p, f) = r.frame(at);
            let n = f.perp();
            let settled = *state != Decision::Pending;
            let side = if i == 5 { 1. } else { -1. };
            for x in [-0.71, 0.71] {
                let a = p + n * x;
                let b = a + f * 4.5 + n * side * if settled { 0.03 } else { 0.34 };
                ribbon(m, a, b, 0.09, 0.063, 0xa3a5a8);
            }
            let yaw = f.x.atan2(-f.y);
            let signal = p + n * 1.92 + f * 0.8;
            m.cuboid(xyz(signal, 1.58), Vec3::new(0.06, 3.2, 0.06), yaw, 0x444b4c);
            m.cuboid(
                xyz(signal, 3.28),
                Vec3::new(0.54, 0.58, 0.14),
                yaw,
                0x191c1e,
            );
            let color = if settled {
                LIT | 0x61ffb9
            } else {
                LIT | 0xffb429
            };
            for j in 0..5 {
                let x = if settled {
                    0.
                } else {
                    side * (j as f32 - 2.) * 0.06
                };
                m.cuboid(
                    xyz(signal + n * x - f * 0.08, 3.12 + j as f32 * 0.081),
                    Vec3::new(0.055, 0.058, 0.012),
                    yaw,
                    color,
                );
            }
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn wechsel_sichtbar_auch_wenn_der_zug_steht() {
        let r = Route::load().unwrap();
        let mut g = Game::new(&r);
        let life = StreetLife::load().unwrap();
        let frame = |g: &Game| {
            let mut m = Mesh::default();
            life.draw(&mut m, &r, g, 1, xyz(r.stops[0], 2.));
            m.vertices
                .into_iter()
                .filter(|v| v.position[1] > 0.3 && v.position[1] < 2.3)
                .map(|v| v.position)
                .collect::<Vec<_>>()
        };
        let waiting = frame(&g);
        assert!(!waiting.is_empty());
        g.exchange = Some(2.4);
        assert_ne!(waiting, frame(&g));
    }
}
