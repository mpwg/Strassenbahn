// SPDX-License-Identifier: AGPL-3.0-or-later
use super::*;
use crate::game::{Decision, Direction};
use egui::{Align2, Color32 as C, FontId, Painter, Pos2, Rect, pos2, vec2};
use egui_wgpu::{Renderer, ScreenDescriptor};

const RED: C = C::from_rgb(207, 26, 52);
const PAPER: C = C::from_rgb(253, 251, 245);
const INK: C = C::from_rgb(18, 34, 52);
const SUB: C = C::from_rgb(73, 89, 101);
const GREY: C = C::from_rgb(230, 232, 231);
const DIM: C = C::from_rgb(197, 213, 225);
const MINT: C = C::from_rgb(98, 236, 191);
const GOLD: C = C::from_rgb(255, 201, 87);
const MODELS: [&str; 4] = ["E2 + c5", "ULF A", "ULF B", "Flexity"];
fn scale([w, h]: [u32; 2]) -> f32 {
    (w as f32 / 1280.).min(h as f32 / 720.).max(0.1)
}
fn rect(x: f32, y: f32, w: f32, h: f32) -> Rect {
    Rect::from_min_size(pos2(x, y), vec2(w, h))
}
fn panel(p: &Painter, r: Rect, c: C) {
    p.rect_filled(r.translate(vec2(0., 4.)), 13, C::from_black_alpha(42));
    p.rect_filled(r, 13, c);
}
fn text(p: &Painter, at: Pos2, a: Align2, msg: impl ToString, sz: f32, c: C) {
    p.text(at, a, msg, FontId::proportional(sz), c);
}
fn left(p: &Painter, x: f32, y: f32, txt: impl ToString, sz: f32, c: C) {
    text(p, pos2(x, y), Align2::LEFT_CENTER, txt, sz, c);
}
fn center(p: &Painter, x: f32, y: f32, txt: impl ToString, sz: f32, c: C) {
    text(p, pos2(x, y), Align2::CENTER_CENTER, txt, sz, c);
}

pub struct Button {
    pub key: KeyCode,
    pub rect: Rect,
    label: &'static str,
    color: C,
    size: f32,
}
impl Play {
    // Dieselbe Geometrie in logischen Punkten zum Zeichnen und in Pixeln zur Eingabe.
    pub fn buttons(&self, size: [u32; 2]) -> Vec<Button> {
        let zoom = scale(size);
        let mut b = self.layout(size[0] as f32 / zoom, size[1] as f32 / zoom);
        for v in &mut b {
            v.rect = Rect::from_min_max(v.rect.min * zoom, v.rect.max * zoom);
        }
        b
    }
    fn layout(&self, w: f32, h: f32) -> Vec<Button> {
        if self.freie_sicht() {
            return Vec::new();
        }
        let mut b = Vec::with_capacity(12);
        let mut add = |key, rect, label, color, size| {
            b.push(Button {
                key,
                rect,
                label,
                color,
                size,
            })
        };
        if self.keys.paused {
            let y = h * 0.5 - 312.;
            for (i, key) in [Digit1, Digit2, Digit3, Digit4].into_iter().enumerate() {
                add(
                    key,
                    rect(62. + 98. * i as f32, y + 267., 91., 53.),
                    MODELS[i],
                    if self.selected == i { INK } else { GREY },
                    19.,
                );
            }
            add(
                KeyB,
                rect(62., y + 351., 189., 49.),
                if self.assist {
                    "Bremshilfe an"
                } else {
                    "Bremshilfe aus"
                },
                GREY,
                17.,
            );
            add(
                KeyT,
                rect(259., y + 351., 188., 49.),
                if self.manual {
                    "Türen manuell"
                } else {
                    "Türen automatisch"
                },
                GREY,
                17.,
            );
            add(
                KeyC,
                rect(62., y + 409., 189., 49.),
                if self.cockpit {
                    "Führerstand"
                } else {
                    "Außenansicht"
                },
                GREY,
                17.,
            );
            add(
                KeyM,
                rect(259., y + 409., 188., 49.),
                if self.muted { "Ton aus" } else { "Ton an" },
                GREY,
                17.,
            );
            if self.running() {
                add(KeyP, rect(62., y + 486., 188., 64.), "Fortsetzen", RED, 22.);
                add(
                    KeyR,
                    rect(259., y + 486., 188., 64.),
                    "Neue Fahrt",
                    INK,
                    22.,
                );
            } else {
                add(
                    Enter,
                    rect(62., y + 486., 385., 64.),
                    "Fahrt starten",
                    RED,
                    25.,
                );
            }
        } else {
            add(KeyP, rect(w - 86., 22., 64., 70.), "", INK, 24.);
            if self.touch_ui {
                for (i, (k, label)) in [(ArrowLeft, ""), (ArrowUp, ""), (ArrowRight, "")]
                    .into_iter()
                    .enumerate()
                {
                    add(
                        k,
                        rect(24. + 110. * i as f32, h - 135., 100., 108.),
                        label,
                        INK,
                        48.,
                    );
                }
                add(KeyH, rect(24., h - 202., 155., 57.), "Glocke", INK, 20.);
                add(KeyC, rect(189., h - 202., 155., 57.), "Kamera", INK, 20.);
                add(
                    KeyS,
                    rect(w - 309., h - 156., 137., 129.),
                    "Bremsen",
                    RED,
                    24.,
                );
                add(
                    KeyW,
                    rect(w - 162., h - 156., 138., 129.),
                    "Fahren",
                    MINT,
                    24.,
                );
                if self.manual {
                    add(
                        Space,
                        rect(w - 309., h - 223., 285., 57.),
                        "Türen",
                        INK,
                        21.,
                    );
                }
            }
        }
        b
    }
}

fn menu(p: &Painter, play: &Play, h: f32) {
    let y = h * 0.5 - 312.;
    panel(p, rect(30., y, 449., 624.), PAPER);
    p.rect_filled(rect(62., y + 32., 49., 37.), 6, RED);
    center(p, 86., y + 50., "1", 26., PAPER);
    left(p, 125., y + 51., "WIEN     /     RINGSTRASSE", 16., RED);
    let g = &play.game;
    left(
        p,
        60.,
        y + 110.,
        if g.finished {
            "Ziel erreicht"
        } else if play.started {
            "Fahrt pausiert"
        } else {
            "Straßenbahn"
        },
        51.,
        INK,
    );
    if play.started {
        let n = g
            .decisions
            .iter()
            .filter(|v| **v == Decision::Player)
            .count();
        left(
            p,
            62.,
            y + 167.,
            format!("{} Punkte   ·   Beste Kombo ×{}", g.score, g.best),
            22.,
            INK,
        );
        left(
            p,
            62.,
            y + 202.,
            format!("{} von 10 Halten   /   {} von 6 Weichen", g.served, n),
            17.,
            SUB,
        );
    } else {
        p.line_segment([pos2(71., y + 166.), pos2(71., y + 202.)], (3., RED));
        for (dy, name) in [(166., &play.route.names[0]), (202., &play.route.names[9])] {
            p.circle_filled(pos2(71., y + dy), 7., RED);
            p.circle_filled(pos2(71., y + dy), 3.7, PAPER);
            left(p, 91., y + dy, name, 21., INK);
        }
    }
    left(p, 62., y + 244., "GARNITUR", 14., SUB);
    text(
        p,
        pos2(447., y + 244.),
        Align2::RIGHT_CENTER,
        format!("{:.1} m", tram::length(play.selected)).replace('.', ","),
        16.,
        SUB,
    );
    let hint = if play.touch_ui {
        "Zum Umsehen über das Bild wischen"
    } else if play.keys.pad {
        "Steuerkreuz wählen    ·    A bestätigen"
    } else if play.running() {
        "P  Fortsetzen      R  Neu starten"
    } else {
        "Pfeiltasten   Auswählen       Enter   Starten"
    };
    center(p, 254., y + 586., hint, 16., SUB);
}

fn drive(p: &Painter, play: &Play, w: f32, h: f32) {
    let g = &play.game;
    let d = g.dist(&play.route);
    let speed = g.speed.abs();
    let near = g.inside(&play.route);
    let t = g.exchange;
    let hint = if t.is_some_and(|v| play.manual && v == Game::READY) {
        "Türen schließen"
    } else if t.is_some_and(|v| v > Game::READY) {
        "Türen schließen …"
    } else if t.is_some() {
        "Fahrgastwechsel"
    } else if near && speed < 0.08 && play.manual {
        "Türen öffnen"
    } else if d < -6. {
        "Bremse halten zum Zurücksetzen"
    } else if near {
        "Hier halten"
    } else if play.assist && d <= speed * speed / 5.4 + 1. {
        "Bremshilfe aktiv"
    } else if !play.assist && d < speed * speed / 8.2 + speed * 0.55 + 1. {
        "Jetzt bremsen"
    } else if speed < 0.08 {
        "Abfahren"
    } else {
        ""
    };
    panel(p, rect(22., 22., 419., 92.), INK);
    p.rect_filled(rect(36., 36., 59., 63.), 8, RED);
    center(p, 65., 67., "1", 36., PAPER);
    left(
        p,
        110.,
        48.,
        format!("HALT {:02} / 10      ·      {:.0} m", g.next + 1, d.abs()),
        16.,
        if near { MINT } else { DIM },
    );
    left(p, 109., 82., &play.route.names[g.next], 23., PAPER);
    panel(p, rect(w - 324., 22., 228., 70.), INK);
    left(p, w - 307., 56., format!("{:05}", g.score), 29., PAPER);
    text(
        p,
        pos2(w - 113., 57.),
        Align2::RIGHT_CENTER,
        format!("×{}", g.combo),
        26.,
        GOLD,
    );
    if let Some((_, dir, left_m)) = g.upcoming(&play.route) {
        let x = w * 0.5;
        panel(p, rect(x - 139., 22., 278., 88.), GOLD);
        arrow(p, pos2(x - 87., 60.), dir, INK);
        left(
            p,
            x - 35.,
            59.,
            format!("Weiche   {:.0} m", left_m),
            21.,
            INK,
        );
        p.rect_filled(
            rect(
                x - 125.,
                95.,
                250. * (left_m / Game::SIGNAL).clamp(0., 1.),
                5.,
            ),
            2,
            INK,
        );
    }
    if g.notice_time > 0. {
        panel(p, rect(w * 0.5 - 161., 126., 322., 47.), INK);
        center(p, w * 0.5, 149., &g.notice, 20., MINT);
    }
    let x = w * 0.5;
    let brake = if play.assist {
        "Bremshilfe an"
    } else {
        "Bremshilfe aus"
    };
    let doors = if play.manual {
        "Türen manuell"
    } else {
        "Türen automatisch"
    };
    if play.cockpit {
        // Instrumente und Sicht durch die Frontscheibe frei halten.
        panel(p, rect(22., 122., 419., 50.), INK);
        left(p, 39., 146., format!("{:.0} km/h", speed * 3.6), 20., PAPER);
        if hint.is_empty() {
            left(p, 145., 146., format!("{brake}   ·   {doors}"), 16., DIM);
        } else {
            left(
                p,
                145.,
                144.,
                hint,
                17.,
                if near || t.is_some() { MINT } else { GOLD },
            );
            progress_bar(p, 145., 160., d, t);
        }
    } else {
        let y = if play.touch_ui {
            h - 107.
        } else if g.clock < 10. {
            h - 146.
        } else {
            h - 101.
        };
        panel(p, rect(x - 187., y, 374., 81.), INK);
        center(
            p,
            x - 138.,
            y + 30.,
            format!("{:.0}", speed * 3.6),
            32.,
            PAPER,
        );
        center(p, x - 138., y + 59., "km/h", 15., DIM);
        if hint.is_empty() {
            left(p, x - 86., y + 27., brake, 17., DIM);
            left(p, x - 86., y + 54., doors, 17., DIM);
        } else {
            left(
                p,
                x - 86.,
                y + 29.,
                hint,
                if hint.len() > 24 { 15. } else { 19. },
                if near || t.is_some() { MINT } else { GOLD },
            );
            progress_bar(p, x - 86., y + 55., d, t);
        }
    }
    if !play.touch_ui && g.clock < 10. {
        let help = if play.keys.pad {
            "RT / LT   Fahren     Steuerkreuz   Weiche     Y   Kamera     B   Glocke     X   Bremshilfe     RB / A   Türen     Start   Pause"
        } else {
            "W / S   Fahren      Pfeile   Weiche      C   Kamera      H   Glocke      B   Bremshilfe      T / Leertaste   Türen      P   Pause"
        };
        panel(p, rect(x - 507., h - 54., 1014., 39.), INK);
        center(p, x, h - 35., help, 16., PAPER);
    }
}
fn progress_bar(p: &Painter, x: f32, y: f32, d: f32, t: Option<f32>) {
    let fraction = t.map_or_else(|| (1. - d.abs() / 96.).clamp(0., 1.), |sec| sec / Game::END);
    p.rect_filled(rect(x, y, 250., 5.), 3, SUB);
    p.rect_filled(rect(x, y, 250. * fraction, 5.), 3, MINT);
}
fn arrow(p: &Painter, at: Pos2, dir: Direction, c: C) {
    let d = match dir {
        Direction::Left => vec2(-1., 0.),
        Direction::Straight => vec2(0., -1.),
        Direction::Right => vec2(1., 0.),
    };
    let n = vec2(-d.y, d.x);
    let point = at + d * 20.;
    for other in [at - d * 20., at + d * 3. + n * 17., at + d * 3. - n * 17.] {
        p.line_segment([point, other], (6., c));
    }
}
fn paint(p: &Painter, play: &Play, w: f32, h: f32) {
    if play.keys.paused {
        menu(p, play, h);
    } else {
        drive(p, play, w, h);
    }
    for b in play.layout(w, h) {
        let bg = if play.keys.pressed(b.key) {
            GOLD
        } else {
            b.color
        };
        p.rect_filled(b.rect, 10, bg);
        let c = if bg == INK || bg == RED { PAPER } else { INK };
        let at = b.rect.center();
        match b.key {
            ArrowLeft => arrow(p, at, Direction::Left, c),
            ArrowUp => arrow(p, at, Direction::Straight, c),
            ArrowRight => arrow(p, at, Direction::Right, c),
            KeyP if !play.keys.paused => {
                for offset in [-7., 7.] {
                    p.rect_filled(rect(at.x + offset - 3., at.y - 12., 6., 24.), 1, c);
                }
            }
            _ => text(p, at, Align2::CENTER_CENTER, b.label, b.size, c),
        }
    }
}
pub struct Hud {
    ctx: egui::Context,
    gpu: Renderer,
}
impl Hud {
    pub fn new(device: &wgpu::Device, format: wgpu::TextureFormat) -> Self {
        Self {
            ctx: egui::Context::default(),
            gpu: Renderer::new(device, format, Default::default()),
        }
    }
    pub fn draw(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        encoder: &mut wgpu::CommandEncoder,
        view: &wgpu::TextureView,
        size: [u32; 2],
        play: &Play,
    ) {
        let zoom = scale(size);
        let dims = vec2(size[0] as f32, size[1] as f32) / zoom;
        let mut input = egui::RawInput {
            screen_rect: Some(Rect::from_min_size(Pos2::ZERO, dims)),
            ..Default::default()
        };
        input
            .viewports
            .get_mut(&egui::ViewportId::ROOT)
            .unwrap()
            .native_pixels_per_point = Some(zoom);
        let mut output = self.ctx.run_pass(input, |ctx| {
            paint(&ctx.debug_painter(), play, dims.x, dims.y)
        });
        let shapes = self.ctx.tessellate(output.shapes, output.pixels_per_point);
        for (id, delta) in &output.textures_delta.set {
            for piece in delta {
                self.gpu.update_texture(device, queue, *id, piece);
            }
        }
        let screen = ScreenDescriptor {
            size_in_pixels: size,
            pixels_per_point: output.pixels_per_point,
        };
        let cmds = self
            .gpu
            .update_buffers(device, queue, encoder, &shapes, &screen);
        if !cmds.is_empty() {
            queue.submit(cmds);
        }
        let pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view,
                resolve_target: None,
                depth_slice: None,
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Load,
                    store: wgpu::StoreOp::Store,
                },
            })],
            ..Default::default()
        });
        self.gpu
            .render(&mut pass.forget_lifetime(), &shapes, &screen);
        for id in &output.textures_delta.free {
            self.gpu.free_texture(id);
        }
        output.textures_delta.clear();
    }
}
