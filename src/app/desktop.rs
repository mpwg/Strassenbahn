// SPDX-License-Identifier: AGPL-3.0-or-later
use super::{Play, screen::Screen};
use crate::{controls::Pad, ton::Ton};
use anyhow::{Result, ensure};
use glam::Vec2;
use std::time::Instant;
use winit::{
    application::ApplicationHandler,
    event::{MouseButton, TouchPhase, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode::*, PhysicalKey},
    window::WindowId,
};

struct App {
    play: Play,
    screen: Option<Screen>,
    pad: Option<Pad>,
    sound: Option<Ton>,
    last: Instant,
    cursor: Vec2,
    smoke: Option<Vec<f32>>,
    attempts: usize,
    fullscreen: bool,
    error: Option<anyhow::Error>,
}
impl App {
    fn redraw(&mut self, events: &ActiveEventLoop) -> Result<()> {
        let Some(s) = &mut self.screen else {
            return Ok(());
        };
        let now = Instant::now();
        let elapsed = (now - self.last).as_secs_f32();
        self.last = now;
        let dt = elapsed.min(0.08);
        let p = &mut self.play;
        if s.focused
            && let Some(pad) = &mut self.pad
        {
            let was = p.keys.paused;
            let actions = pad.update(&mut p.keys, dt);
            if !was && p.keys.paused {
                p.pause();
            }
            for k in actions {
                p.key(k);
            }
        }
        if let Some(samples) = &mut self.smoke {
            match samples.len() {
                1 => {
                    p.key(Enter);
                    p.muted = true;
                    p.assist = true;
                    p.game.s = p.route.switches[0] - 90.;
                    p.game.next = 2;
                    p.game.speed = 12.;
                    p.keys.held.insert(KeyW);
                }
                48 => p.key(ArrowRight),
                100 | 260 | 350 => p.key(KeyC),
                185 => p.keys.look.x = 0.85,
                290 => {
                    p.pause();
                    p.key(KeyP);
                    p.keys.held.insert(KeyW);
                }
                _ => {}
            }
        }
        s.observe(p, elapsed);
        let frame = p.tick(dt);
        if let Some(a) = &mut self.sound {
            a.update(frame);
        }
        let drawn = s.render(p)?;
        if let Some(samples) = &mut self.smoke {
            if !drawn {
                self.attempts += 1;
                ensure!(
                    samples.is_empty() && self.attempts < 120,
                    "Testfahrt ohne Fensterausgabe nach {} Bildern",
                    samples.len()
                );
                return Ok(());
            }
            samples.push(elapsed * 1000.);
            if samples.len() == 481 {
                ensure!(
                    p.game.decisions[0] == crate::game::Decision::Player
                        && p.game.s > p.route.switches[0] - 90.
                        && !p.keys.paused,
                    "Testfahrt unterbrochen"
                );
                let t = &mut samples[81..];
                t.sort_by(f32::total_cmp);
                println!(
                    "{} Bildintervalle · {:.1} FPS · p95 {:.2} ms · {} über 16,67 ms · {:?} · innen {:?} · Fenster {:?}",
                    t.len(),
                    t.len() as f32 * 1000. / t.iter().sum::<f32>(),
                    t[t.len() * 95 / 100 - 1],
                    t.iter().filter(|v| **v > 1000. / 60.).count(),
                    s.gfx.quality,
                    s.gfx.internal_size(),
                    s.gfx.size
                );
                events.exit();
            }
        }
        Ok(())
    }
    fn fail(&mut self, events: &ActiveEventLoop, error: anyhow::Error) {
        self.error = Some(error);
        events.exit();
    }
}
impl ApplicationHandler for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.screen.is_none() {
            match Screen::new(events, &mut self.play, self.fullscreen) {
                Ok(s) => {
                    self.screen = Some(s);
                    self.last = Instant::now();
                }
                Err(e) => self.fail(events, e),
            }
        }
    }
    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        if self.play.quit {
            events.exit();
        } else if let Some(s) = &self.screen
            && (s.focused || self.smoke.is_some())
        {
            s.window.request_redraw();
        }
    }
    fn window_event(&mut self, events: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        let Some(s) = &mut self.screen else { return };
        let p = &mut self.play;
        match event {
            WindowEvent::CloseRequested => events.exit(),
            WindowEvent::Focused(f) => {
                s.focused = f;
                self.last = Instant::now();
                if f {
                    if let Some(pad) = &mut self.pad {
                        pad.restore_focus(&mut p.keys);
                    }
                } else {
                    p.pause();
                    if let Some(a) = &mut self.sound {
                        a.update(p.tick(0.));
                    }
                }
                s.window.request_redraw();
            }
            WindowEvent::KeyboardInput { event, .. } if s.focused => {
                if let PhysicalKey::Code(k) = event.physical_key {
                    p.keys.pad = false;
                    if event.state.is_pressed() {
                        if !event.repeat {
                            p.key(k);
                            if !p.keys.paused {
                                p.keys.held.insert(k);
                            }
                        }
                    } else {
                        p.keys.held.remove(&k);
                    }
                }
            }
            WindowEvent::CursorMoved { position, .. } => {
                self.cursor = Vec2::new(position.x as f32, position.y as f32);
                if p.keys.touches.contains_key(&0) {
                    p.touch(s.gfx.size, 0, self.cursor, TouchPhase::Moved);
                }
            }
            WindowEvent::MouseInput {
                button: MouseButton::Left,
                state,
                ..
            } if s.focused => {
                p.keys.pad = false;
                p.touch(
                    s.gfx.size,
                    0,
                    self.cursor,
                    if state.is_pressed() {
                        TouchPhase::Started
                    } else {
                        TouchPhase::Ended
                    },
                );
            }
            WindowEvent::RedrawRequested => {
                if let Err(e) = self.redraw(events) {
                    self.fail(events, e);
                }
            }
            WindowEvent::Resized(_) => s.window.request_redraw(),
            _ => {}
        }
    }
}
pub fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if let Some(i) = args.iter().position(|a| a == "--bilder") {
        return super::pictures(args.get(i + 1).map_or("aufnahmen", String::as_str));
    }
    let test = args.iter().any(|a| a == "--testfahrt");
    let sdl = sdl3::init()?;
    let pad = Pad::open(&sdl)
        .inspect_err(|e| eprintln!("Controller nicht verfügbar: {e}"))
        .ok();
    let mut play = Play::new()?;
    if args.iter().any(|a| a == "--touch") {
        play.touch_ui = true;
    }
    let mut app = App {
        play,
        pad,
        screen: None,
        sound: super::audio(),
        cursor: Vec2::ZERO,
        last: Instant::now(),
        smoke: test.then(Vec::new),
        attempts: 0,
        fullscreen: cfg!(target_os = "macos") && !args.iter().any(|a| a == "--fenster"),
        error: None,
    };
    EventLoop::new()?.run_app(&mut app)?;
    if let Some(e) = app.error {
        return Err(e);
    }
    Ok(())
}
