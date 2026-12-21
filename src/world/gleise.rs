// SPDX-License-Identifier: AGPL-3.0-or-later
use super::{LIT, Mat4, Mesh, Result, Route, Vec2, Vec3, assets, basis, ensure, xyz};
use crate::model::Model;
use serde::Deserialize;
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
pub(super) fn ribbon(m: &mut Mesh, a: Vec2, b: Vec2, w: f32, h: f32, color: u32) {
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
