// SPDX-License-Identifier: AGPL-3.0-or-later
//! Gleisprofile in lokalen Querkoordinaten, Fahrzeuge und Reisende.
use crate::{
    assets,
    game::{Decision, Game},
    mesh::{LIT, Mesh, xyz},
    rig::{Motion, Rig},
    route::Route,
    tram, wien,
};
use anyhow::{Result, ensure};
use glam::{Mat4, Vec2, Vec3};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CityDetail {
    Light,
    Adaptive,
    Compact,
    Full,
}

mod alltag;
mod gleise;
use gleise::ribbon;
pub use gleise::tracks;
fn basis(p: Vec3, f: Vec2) -> Mat4 {
    Mat4::from_cols(
        xyz(f.perp(), 0.).extend(0.),
        Vec3::Y.extend(0.),
        xyz(-f, 0.).extend(0.),
        p.extend(1.),
    )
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
    alltag: alltag::Alltag,
    people: Rig,
    cars: Rig,
    lanes: Vec<[f32; 3]>,
}
impl StreetLife {
    pub fn load() -> Result<Self> {
        let life = Self {
            alltag: alltag::Alltag::load()?,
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
        self.pavement(m, eye, g.clock);
        self.alltag.traffic(m, r, g, eye);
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
                let t = if serving {
                    g.exchange.unwrap_or(0.)
                } else {
                    0.
                };
                let mut person = |j: usize, pos: Vec2, heading: Vec2, walk: Option<f32>| {
                    let base = xyz(pos, 0.20);
                    let range = eye.distance(base);
                    if range > 105. {
                        return;
                    }
                    let (carry, gesture) = alltag::gesture(j, g.clock, walk.is_none());
                    let pose = Motion {
                        carry,
                        gesture,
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
