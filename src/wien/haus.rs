// SPDX-License-Identifier: AGPL-3.0-or-later
//! Gründerzeitfassaden und Nachkriegsbauten. Erdgeschosse nur an sichtbaren Fronten.
use super::City;
use crate::{
    assets,
    mesh::{Mesh, xyz},
    model::Model,
    route::Route,
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Vec2, Vec3};
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

#[derive(Deserialize)]
struct Shop {
    n: usize,
    full: Model,
    light: Model,
}

#[derive(Deserialize)]
struct Parts {
    height: f32,
    awning_width: f32,
    bay_width: f32,
    pier_width: f32,
    shops: Vec<Shop>,
    awning: Model,
    windows: Vec<Model>,
    displays: BTreeMap<String, Model>,
    reveals: Vec<Model>,
    wall_slot: u32,
    accent_slot: u32,
    sign_slot: u32,
}

pub(super) struct Style {
    parts: Parts,
    palette: [u32; 256],
    walls: Vec<u32>,
    roofs: Vec<u32>,
    colors: Vec<u32>,
    signs: Vec<(Vec2, String, u32)>,
}

fn color(v: &Value) -> Result<u32> {
    Ok(u32::from_str_radix(
        v.as_str()
            .context("Farbwert fehlt")?
            .trim_start_matches('#'),
        16,
    )?)
}

impl Style {
    pub(super) fn load() -> Result<Self> {
        let parts: Parts = assets::load_json("haus/bauteile.json")?;
        ensure!(
            !parts.shops.is_empty()
                && !parts.windows.is_empty()
                && !parts.displays.is_empty()
                && !parts.reveals.is_empty()
                && parts.shops.iter().all(|s| s.n > 0)
                && parts.height > 0.
                && parts.bay_width > 0.
                && parts.awning_width > 0.,
            "Fehlende Bauteile"
        );
        let source: Value = assets::load_json("architektur.json")?;
        let mapping: BTreeMap<u8, String> = assets::load_json("haus/farben.json")?;
        let mut palette = [0; 256];
        for (i, p) in mapping {
            palette[i as usize] = color(
                source
                    .pointer(&p)
                    .with_context(|| format!("Farbe {p} fehlt"))?,
            )?;
        }
        let list = |path: &str| {
            source
                .pointer(path)
                .and_then(Value::as_array)
                .filter(|a| !a.is_empty())
                .with_context(|| format!("Keine Farben bei {path}"))
        };
        let signs: Vec<(Vec2, String, String)> = assets::load_json("wien/auslagen.json")?;
        Ok(Self {
            parts,
            palette,
            walls: list("/facade/walls")?
                .iter()
                .map(color)
                .collect::<Result<_>>()?,
            roofs: list("/facade/roofs")?
                .iter()
                .map(color)
                .collect::<Result<_>>()?,
            colors: list("/shops")?
                .iter()
                .map(|s| color(&s["color"]))
                .collect::<Result<_>>()?,
            signs: signs
                .into_iter()
                .map(|(p, name, rgb)| Ok((p, name, u32::from_str_radix(&rgb, 16)?)))
                .collect::<Result<_>>()?,
        })
    }

    fn tint(&self, wall: u32, accent: u32) -> impl Fn(u32) -> u32 {
        move |v| {
            let code = v & 0xffffff;
            let rgb = if code == self.parts.wall_slot {
                wall
            } else if code == self.parts.accent_slot || code == self.parts.sign_slot {
                accent
            } else {
                self.palette.get(code as usize).copied().unwrap_or(code)
            };
            (v & 0xff000000) | rgb
        }
    }

    pub(super) fn build(&self, m: &mut Mesh, route: &Route, city: &City, tablet: bool) {
        for (i, h) in route.buildings.iter().enumerate() {
            if city.replaced.binary_search(&i).is_ok() {
                continue;
            }
            let Some(&corner) = h.base.first() else {
                continue;
            };
            let seed = (corner.x.mul_add(4.3, h.base[0].y * 2.7)).abs() as usize;
            let wall = self.walls[seed % self.walls.len()];
            let roof = self.roofs[(seed / 7) % self.roofs.len()];
            let floors = h.storeys();
            let modern = h.modern_style();
            let mut points = Vec::with_capacity(h.base.len() * 2);
            for (j, (&a, &b)) in h.base.iter().zip(h.base.iter().cycle().skip(1)).enumerate() {
                points.extend([a.x as f64, a.y as f64]);
                let width = a.distance(b);
                let bays = (width / if modern { 2.35 } else { 3.43 }).round().max(1.);
                let front = city
                    .fronts
                    .binary_search_by_key(&(i, j), |&(u, v, _)| (u, v))
                    .ok();
                let first = if front.is_some() && floors >= 2 {
                    (h.height / floors as f32 + 0.4).clamp(3.35, 4.7)
                } else {
                    0.
                };
                if width < 1.6 || h.height < 3. {
                    m.quad(
                        xyz(a, -0.1),
                        xyz(b, -0.1),
                        xyz(b, h.height),
                        xyz(a, h.height),
                        wall,
                    );
                    continue;
                }
                let levels = floors as f32 - f32::from(first > 0.);
                m.facade(
                    xyz(a, first - 0.05),
                    xyz(b, first - 0.05),
                    h.height + 0.05 - first,
                    bays,
                    levels,
                    if modern { wall | 0x08000000 } else { wall },
                );
                if let Some(ix) = front
                    && first > 0.
                {
                    let distance = city.fronts[ix].2;
                    let f = Front {
                        origin: (a + b) * 0.5,
                        axis: (b - a) / width,
                        width,
                        height: first,
                        wall,
                        seed: seed + j,
                        style: self,
                    };
                    f.stores(m, tablet || distance > 38.);
                    f.strip(m, first, 0.24, 0.42, 0xdaceba);
                    f.strip(m, h.height - 0.42, 0.47, 0.62, 0xcebfae);
                    let step = (h.height - first) / levels;
                    for k in 1..floors {
                        let y = first + step * k as f32;
                        f.strip(
                            m,
                            y - 0.23,
                            if modern { 0.27 } else { 0.14 },
                            0.22,
                            if modern { 0x9a9791 } else { 0xe7ded2 },
                        );
                    }
                    if !modern && !tablet && distance < 35. {
                        let step_x = width / bays;
                        for k in 0..bays as usize {
                            let x = step_x * (k as f32 + 0.5) - width * 0.5;
                            let window = &self.parts.windows[seed % self.parts.windows.len()];
                            window.place_tinted(
                                m,
                                f.transform(x, first, step_x, step / 3.6),
                                self.tint(wall, wall),
                            );
                        }
                    }
                }
            }
            if let Some(survey) = &h.survey {
                let v = |id: usize| survey.vertices[id] + Vec3::Y * h.height;
                for &[i, j, k] in &survey.panels {
                    m.tri(v(i), v(j), v(k), roof);
                }
                for &[i, j] in &survey.sides {
                    let a = v(i);
                    let b = v(j);
                    let x = a.with_y(h.height);
                    let y = b.with_y(h.height);
                    if x != a {
                        m.tri(a, b, x, wall);
                    }
                    if b != y {
                        m.tri(b, y, x, wall);
                    }
                }
            }
            // Die Traufplatte schließt Zentimeterlücken zum vereinfachten Grundriss.
            if let Ok(indices) = earcutr::earcut(&points, &[], 2) {
                for ids in indices.as_chunks::<3>().0 {
                    let [a, b, c] = ids.map(|i| xyz(h.base[i], h.height - 0.035));
                    m.tri(a, b, c, roof);
                }
            }
        }
    }
}

struct Front<'a> {
    origin: Vec2,
    axis: Vec2,
    width: f32,
    height: f32,
    wall: u32,
    seed: usize,
    style: &'a Style,
}

impl Front<'_> {
    fn transform(&self, x: f32, y: f32, w: f32, h: f32) -> Mat4 {
        Mat4::from_cols(
            xyz(self.axis * w, 0.).extend(0.),
            (Vec3::Y * h).extend(0.),
            xyz(self.axis.perp(), 0.).extend(0.),
            xyz(self.origin + self.axis * x, y).extend(1.),
        )
    }

    fn strip(&self, m: &mut Mesh, y: f32, h: f32, d: f32, c: u32) {
        m.prism(
            xyz(self.origin, y),
            xyz(self.axis * self.width * 0.5, 0.),
            xyz(self.axis.perp() * d, 0.),
            h,
            c,
        );
    }

    fn stores(&self, m: &mut Mesh, light: bool) {
        let parts = &self.style.parts;
        let count = (self.width / 14.).round().max(1.) as usize;
        let w = self.width / count as f32;
        let sy = self.height / parts.height;
        let bay_count = (w / parts.bay_width).round() as usize;
        let shop = parts
            .shops
            .iter()
            .min_by_key(|s| s.n.abs_diff(bay_count))
            .unwrap();
        let sx = w / (parts.bay_width * shop.n as f32 + parts.pier_width);
        for i in 0..count {
            let x = (i as f32 + 0.5) * w - self.width / 2.;
            let center = self.origin + self.axis * x;
            let seed = self.seed + 7 * i;
            let sign = self
                .style
                .signs
                .iter()
                .filter(|(p, _, _)| {
                    let v = *p - center;
                    v.dot(self.axis).abs() <= w * 0.5 && v.perp_dot(self.axis).abs() < 4.5
                })
                .min_by(|a, b| {
                    center
                        .distance_squared(a.0)
                        .total_cmp(&center.distance_squared(b.0))
                });
            let accent = sign.map_or(self.style.colors[seed % self.style.colors.len()], |s| s.2);
            let tint = self.style.tint(self.wall, accent);
            let full = !light && (center.length() < 220. || sign.is_some());
            let model = if full { &shop.full } else { &shop.light };
            model.place_tinted(m, self.transform(x, 0., sx, sy), &tint);
            if full {
                let display = match sign.map(|s| s.1.as_str()) {
                    Some("HEMPS VIENNA" | "TRAFIK" | "OPERN APOTHEKE") => "bottles",
                    Some("NOODLEZ" | "KENT" | "AIDA") => "cafe",
                    Some("123 GOLD") => "watches",
                    Some("STEPANEK" | "GLASSWING") => "fashion",
                    _ => "products",
                };
                for bay in 0..shop.n {
                    let shift = (bay as f32 + 0.5 - shop.n as f32 * 0.5) * parts.bay_width * sx;
                    let transform = self.transform(x + shift, 0., sx, sy);
                    parts.reveals[(seed + bay) % parts.reveals.len()]
                        .place_tinted(m, transform, &tint);
                    if bay > 0
                        && let Some(model) = parts.displays.get(display)
                    {
                        model.place_tinted(m, transform, &tint);
                    }
                }
            }
            if (sign.is_some() || (!light && seed.is_multiple_of(4))) && w > 5. {
                parts.awning.place_tinted(
                    m,
                    self.transform(x, 3.06 * sy, (w - 0.44) / parts.awning_width, 1.),
                    &tint,
                );
            }
            if let Some((_, name, _)) = sign {
                let chars = (6 * name.chars().count()).saturating_sub(1).max(1) as f32;
                let unit = (w * 0.8 / chars).min(0.062 * sy);
                let depth = if full { 0.29 } else { 0.14 };
                let start = center - self.axis * (unit * chars / 2.) + self.axis.perp() * depth;
                m.text(
                    xyz(start, 3.42 * sy + 3.5 * unit),
                    xyz(self.axis * unit, 0.),
                    Vec3::NEG_Y * unit,
                    name,
                    0xffe6bc,
                );
            }
        }
    }
}
