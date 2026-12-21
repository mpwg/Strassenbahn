// SPDX-License-Identifier: AGPL-3.0-or-later
//! Schatten der Wiener Gebäude und Bäume für Fernbereich und Tablet in den
//! Boden projizieren. Nur beim Austausch von Stadtgeometrie oder Sonne nötig.
use anyhow::Result;
use glam::{Vec2, Vec3};
use serde::Deserialize;
use strassenbahn::{assets, route::Route, world};

#[derive(Deserialize)]
struct Licht {
    sun: Vec3,
    bodenschatten: Feld,
}
#[derive(Deserialize)]
struct Feld {
    ursprung: Vec2,
    breite: f32,
    datei: String,
}

const KACHEL: usize = 1024;
const RAND: usize = 4;
const PROBEN: usize = 4;
const N: usize = (KACHEL - RAND * 2) * 2 * PROBEN;
struct Schatten(Vec<u8>);
impl Schatten {
    fn dreieck(&mut self, [a, b, c]: [Vec2; 3], dunkel: u8) {
        let v = b - a;
        let w = c - a;
        let det = v.perp_dot(w);
        if det.abs() < 0.01 {
            return;
        }
        let lo = a
            .min(b)
            .min(c)
            .floor()
            .clamp(Vec2::ZERO, Vec2::splat(N as f32))
            .as_uvec2();
        let hi = a
            .max(b)
            .max(c)
            .ceil()
            .clamp(Vec2::ZERO, Vec2::splat(N as f32))
            .as_uvec2();
        for y in lo.y..hi.y {
            let d = Vec2::new(lo.x as f32 + 0.5, y as f32 + 0.5) - a;
            let mut u = d.perp_dot(w) / det;
            let mut t = v.perp_dot(d) / det;
            for x in lo.x..hi.x {
                if u >= 0. && t >= 0. && u + t <= 1. {
                    let p = &mut self.0[y as usize * N + x as usize];
                    *p = (*p).min(dunkel);
                }
                u += w.y / det;
                t -= v.y / det;
            }
        }
    }

    fn mittel(&self, x: usize, y: usize) -> u8 {
        let mut sum = 0;
        for dy in 0..PROBEN {
            let start = (y * PROBEN + dy) * N + x * PROBEN;
            sum += self.0[start..start + PROBEN]
                .iter()
                .map(|&v| v as usize)
                .sum::<usize>();
        }
        (sum / (PROBEN * PROBEN)) as u8
    }
    fn packen(&self) -> Vec<u8> {
        let mut out = vec![0; 4 * KACHEL * KACHEL];
        for y in 0..KACHEL {
            for x in 0..KACHEL {
                for q in 0..4 {
                    let pos = |n: usize, i: usize| {
                        (n + i * (KACHEL - 2 * RAND))
                            .saturating_sub(RAND)
                            .min(N / PROBEN - 1)
                    };
                    out[(y * KACHEL + x) * 4 + q] = self.mittel(pos(x, q % 2), pos(y, q / 2));
                }
            }
        }
        out
    }
}
fn main() -> Result<()> {
    let l: Licht = assets::load_json("material/licht.json")?;
    let feld = l.bodenschatten;
    let r = Route::load()?;
    strassenbahn::wien::validate()?;
    let m = world::city(&r);
    let mut bild = Schatten(vec![255; N * N]);
    let sun = Vec2::new(l.sun.x, l.sun.z) / l.sun.y;
    let proj = |[x, y, z]: [f32; 3]| {
        (Vec2::new(x, z) - sun * y - feld.ursprung) * (N as f32 / feld.breite)
    };
    let mut lod = m.lod_pairs.iter().peekable();
    for (index, face) in m.vertices.as_chunks::<3>().0.iter().enumerate() {
        if let Some((_, far)) = lod.peek()
            && index * 3 >= far.start
        {
            if index * 3 + 3 == far.end {
                lod.next();
            }
            continue;
        }
        if face.iter().all(|v| v.position[1] < 0.37) {
            continue;
        }
        let material = face[0].color >> 24;
        let light = match material {
            8 => 148,
            6 => 101,
            4 | 13 => 93,
            14 => continue,
            _ => 58,
        };
        bild.dreieck(face.map(|v| proj(v.position)), light);
    }
    let file = std::fs::File::create(assets::root().join(feld.datei))?;
    let mut encoder = png::Encoder::new(file, KACHEL as u32, KACHEL as u32);
    encoder.set_color(png::ColorType::Rgba);
    encoder.set_depth(png::BitDepth::Eight);
    let mut png = encoder.write_header()?;
    png.write_image_data(&bild.packen())?;
    png.finish()?;
    Ok(())
}
