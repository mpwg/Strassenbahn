// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::mesh::{LIT, Mesh, xyz};
use glam::{Vec2, Vec3};
use std::f32::consts::TAU;

fn signal(m: &mut Mesh, p: Vec2, face: Vec2, y: f32, green: bool) {
    let x = face.perp();
    let center = p + face * 0.19;
    let v = |offset, height, depth| xyz(center + x * offset + face * depth, y + height);
    m.prism(
        v(0., 0., 0.),
        xyz(x * 0.21, 0.),
        xyz(face * 0.14, 0.),
        1.09,
        0x263336,
    );
    for (i, color) in [
        if green { 0x4e241d } else { LIT | 0xf21606 },
        0x513824,
        if green { LIT | 0x19ce70 } else { 0x1b4e3a },
    ]
    .into_iter()
    .enumerate()
    {
        let level = 0.335 * (1. - i as f32);
        let ring = |k: usize| {
            let angle = TAU * k as f32 / 10.;
            v(angle.cos() * 0.131, level + angle.sin() * 0.131, 0.151)
        };
        for k in 0..10 {
            m.tri(v(0., level, 0.151), ring(k), ring(k + 1), color);
        }
        m.quad(
            v(-0.15, level + 0.15, 0.132),
            v(0.15, level + 0.15, 0.132),
            v(0.15, level + 0.15, 0.33),
            v(-0.15, level + 0.15, 0.33),
            0x212e2e,
        );
    }
}

pub(super) fn lights(m: &mut Mesh, sites: &[(Vec2, Vec2, i8)]) {
    // Der Signalzustand zeigt die Freigabe des Straßenverkehrs entlang des Rings.
    for &(p, face, side) in sites {
        let outward = face.perp() * side as f32;
        m.cuboid(xyz(p, 2.24), Vec3::new(0.118, 4.52, 0.118), 0., 0x54605c);
        m.cuboid(xyz(p, 0.22), Vec3::new(0.26, 0.5, 0.26), 0., 0x454947);
        signal(m, p, face, 3.54, true);
        signal(m, p, outward, 2.61, false);
    }
}

pub(super) fn railing(m: &mut Mesh, bank: &[[Vec2; 2]]) {
    for &[a, b] in bank {
        let x = (b - a) * 0.5;
        let z = x.normalize_or_zero().perp();
        let mid = (a + b) * 0.5;
        m.quad(
            xyz(a, -3.35),
            xyz(b, -3.35),
            xyz(b, 0.),
            xyz(a, 0.),
            0x877b6b,
        );
        m.prism(
            xyz(mid, 0.16),
            xyz(x, 0.),
            xyz(z * 0.24, 0.),
            0.32,
            0xc0ad99,
        );
        for y in [0.71, 1.12] {
            m.prism(xyz(mid, y), xyz(x, 0.), xyz(z * 0.035, 0.), 0.07, 0x40534f);
        }
        let count = (x.length() * 0.88).ceil() as usize;
        for i in 0..count {
            let post = a.lerp(b, i as f32 / count as f32);
            m.cuboid(xyz(post, 0.7), Vec3::new(0.075, 0.89, 0.075), 0., 0x364b48);
        }
    }
}
