// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::{assets, game::Game, route::Route};
use anyhow::Result;
use glam::Vec3;
use serde::Deserialize;

#[derive(Deserialize)]
struct Profil {
    omega: f32,
    quer: f32,
    laengs: f32,
    hub: f32,
}
pub(super) struct Federung {
    profile: [Profil; 4],
    pub position: Vec3,
    velocity: Vec3,
}

impl Federung {
    pub fn load() -> Result<Self> {
        Ok(Self {
            profile: assets::load_json("bahn/federung.json")?,
            position: Vec3::ZERO,
            velocity: Vec3::ZERO,
        })
    }

    pub fn reset(&mut self) {
        self.position = Vec3::ZERO;
        self.velocity = Vec3::ZERO;
    }

    // Exakte Lösung des aperiodischen Grenzfalls mit konstantem Zielwert
    // für diesen Schritt. X nach rechts, Y nach oben, Z in Fahrtrichtung.
    fn react(&mut self, kind: usize, dt: f32, target: Vec3) {
        let w = self.profile[kind].omega;
        let decay = (-w * dt).exp();
        let delta = self.position - target;
        let drift = (self.velocity + w * delta) * dt;
        self.position = target + (delta + drift) * decay;
        self.velocity = (self.velocity - w * drift) * decay;
    }

    pub fn step(&mut self, kind: usize, r: &Route, g: &Game, prev: f32, dt: f32) {
        let dt = dt.clamp(0., 0.1);
        if dt <= 0. {
            return;
        }
        let car = &self.profile[kind];
        let curve = r.frame(g.s - 6.).1.angle_to(r.frame(g.s + 2.).1) / 8.;
        let accel = (g.speed - prev) / dt;
        let lateral = -car.quer * g.speed.powi(2) * curve;
        let roll = (g.speed.abs() / 8.).min(1.);
        let joint = r
            .switches
            .iter()
            .map(|s| (1. - (g.s - s - 1.6).abs() / 1.2).max(0.))
            .sum::<f32>();
        let up = roll * car.hub * ((0.43 * g.s).sin() + 0.58 * (0.78 * g.s).sin() - 3.4 * joint);
        let target = Vec3::new(
            lateral.clamp(-0.027, 0.027),
            up,
            (-car.laengs * accel).clamp(-0.023, 0.023),
        );
        self.react(kind, dt, target);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stand_nach_bremsen_beruhigt_sich_bei_jeder_bildrate() {
        let run = |hz: usize| {
            let mut s = Federung::load().unwrap();
            let dt = 1. / hz as f32;
            for _ in 0..hz {
                s.react(0, dt, Vec3::new(0.026, -0.002, 0.023));
                assert!(s.position.abs().max_element() < 0.027);
            }
            let displaced = s.position;
            assert!(displaced.z > 0.022);
            for _ in 0..hz * 2 {
                s.react(0, dt, Vec3::ZERO);
            }
            assert!(s.position.length() < 0.00001);
            displaced
        };
        assert!(run(30).distance(run(120)) < 0.00001);
    }
}
