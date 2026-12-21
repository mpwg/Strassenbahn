// SPDX-License-Identifier: AGPL-3.0-or-later
//! Getriebe, Lastwechsel und elektrische Bremse.

use super::Frame;
use std::f32::consts::TAU;

#[derive(Default)]
pub(super) struct Drive {
    speed: f32,
    power: f32,
    brake: f32,
    wheel: f32,
    gear: f32,
    magnetic: f32,
    carrier: f32,
    squeal: f32,
    seed: u32,
    noise: f32,
}

fn phase(value: &mut f32, hz: f32, dt: f32) -> f32 {
    *value += TAU * hz * dt;
    if *value >= TAU {
        *value -= TAU;
    }
    *value
}

impl Drive {
    pub(super) fn speed(&self) -> f32 {
        self.speed
    }

    pub(super) fn sample(&mut self, frame: Frame, dt: f32) -> f32 {
        self.speed += (frame.speed - self.speed) * (dt * 38.);
        self.power += (frame.throttle - self.power) * (dt * 17.);
        self.brake += (frame.brake - self.brake) * (dt * 24.);
        let v = self.speed;
        let moving = (v * 1.65).min(1.);
        let load = moving * (self.power + 0.62 * self.brake).min(1.);
        let wheel = phase(&mut self.wheel, v * 0.51, dt);
        let gear = phase(&mut self.gear, 14. + v * 19.7, dt);
        let whine = match frame.kind {
            // Älterer Gleichstromantrieb mit dominierendem Zahneingriff.
            0 => {
                let mesh = phase(&mut self.magnetic, 48. + v * 34.7, dt);
                let brush = phase(&mut self.carrier, 135. + v * 59., dt);
                0.032 * (mesh + 0.7 * wheel.sin()).sin()
                    + 0.012 * (brush + 1.5 * mesh.sin()).sin()
                    + 0.021 * (2. * gear).sin()
            }
            // Gleiche Antriebsfamilie, im längeren B sind weitere
            // Antriebsportale als leicht verstimmte Stimme hörbar.
            1 | 2 => {
                let long = frame.kind == 2;
                let rotor = phase(&mut self.magnetic, 45. + v * 25.2, dt);
                let inverter = phase(&mut self.carrier, 635. + 41. * v.min(7.), dt);
                let motors = if long {
                    0.019 * (rotor + 4.3 * wheel.sin()).sin()
                } else {
                    0.013 * (rotor * 3.).sin()
                };
                motors
                    + 0.024 * rotor.sin()
                    + (if long { 0.009 } else { 0.015 }) * (inverter + 0.64 * rotor.sin()).sin()
            }
            // Flexity mit gedämpftem Fahrwerk und höherer Umrichterlage.
            _ => {
                let rotor = phase(&mut self.magnetic, 39. + v * 22.8, dt);
                let inverter = phase(&mut self.carrier, 1130. + 34. * v.min(9.), dt);
                0.020 * rotor.sin()
                    + 0.013 * (2. * rotor).sin()
                    + 0.008 * (inverter + 1.6 * rotor.sin()).sin()
            }
        };
        // Reibbremse unterhalb der elektrischen Bremswirkung. Der
        // Bremsdruck moduliert sowohl das Rauschen als auch den Pfeifton.
        self.seed = self.seed.wrapping_mul(1664525).wrapping_add(1013904223);
        let white = self.seed as i32 as f32 / i32::MAX as f32;
        self.noise += (white - self.noise) * (dt * 12500.).min(1.);
        let friction = phase(&mut self.squeal, 1310. + v * 24. + 8. * wheel.sin(), dt);
        let shoe = self.brake * moving * (0.28 + 0.72 / (1. + 0.05 * v * v));
        let gears = (0.009 * moving + 0.011 * load) * (gear + 0.24 * wheel.sin()).sin();
        gears
            + whine * load
            + shoe * (0.050 * self.noise + 0.018 * (friction + 0.38 * self.noise).sin())
    }
}
