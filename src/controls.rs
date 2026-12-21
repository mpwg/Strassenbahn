// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::game::{Direction, Input};
use glam::Vec2;
#[cfg(target_os = "android")]
use std::collections::HashMap;
use std::collections::HashSet;
use winit::{event::TouchPhase, keyboard::KeyCode};

#[derive(Default)]
pub struct Controls {
    pub held: HashSet<KeyCode>,
    pub pad: bool,
    pub stick: Input,
    pub look: Vec2,
    pub horn: bool,
    pub paused: bool,
    pub touches: HashMap<u64, (Option<KeyCode>, Vec2)>,
    pub pointer: bool,
    pub turn_key: Option<Direction>,
    pub door: bool,
}
impl Controls {
    pub fn command(&mut self, key: KeyCode) {
        use KeyCode::*;
        match key {
            ArrowLeft => self.turn_key = Some(Direction::Left),
            ArrowUp => self.turn_key = Some(Direction::Straight),
            ArrowRight => self.turn_key = Some(Direction::Right),
            Space => self.door = true,
            _ => (),
        }
    }
    pub fn pressed(&self, key: KeyCode) -> bool {
        self.held.contains(&key) || self.touches.values().any(|(b, _)| *b == Some(key))
    }
    pub fn input(&mut self) -> Input {
        Input {
            throttle: if self.pressed(KeyCode::KeyW) {
                1.
            } else {
                self.stick.throttle
            },
            brake: if self.pressed(KeyCode::KeyS) {
                1.
            } else {
                self.stick.brake
            },
            turn: self.turn_key.take(),
            door: std::mem::take(&mut self.door),
            ..Input::default()
        }
    }
    pub fn clear(&mut self) {
        *self = Self {
            paused: self.paused,
            pad: self.pad,
            ..Self::default()
        };
    }
    pub fn turn(&mut self, d: Vec2) {
        self.look = (self.look + d).clamp(Vec2::new(-2.2, -0.75), Vec2::new(2.2, 0.65));
    }
    pub fn recentre(&mut self, dt: f32) {
        if !self.pointer && !self.touches.values().any(|(k, _)| k.is_none()) {
            self.look *= (-dt * 6.5).exp();
        }
    }
    pub fn touch(&mut self, id: u64, key: Option<KeyCode>, at: Vec2, phase: TouchPhase) {
        match phase {
            TouchPhase::Started => {
                self.touches.insert(id, (key, at));
                if let Some(k) = key {
                    self.command(k)
                }
            }
            TouchPhase::Moved => {
                if let Some((None, prev)) = self.touches.get_mut(&id) {
                    let delta = at - *prev;
                    *prev = at;
                    self.turn(delta * 0.004);
                }
            }
            TouchPhase::Ended | TouchPhase::Cancelled => {
                self.touches.remove(&id);
            }
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use KeyCode::*;
    #[test]
    fn forward_key_is_a_single_switch_action() {
        let mut c = Controls::default();
        c.command(ArrowUp);
        let i = c.input();
        assert_eq!(i.turn, Some(Direction::Straight));
        assert_eq!(i.throttle, 0.);
        assert_eq!(c.input().turn, None);
    }
    #[test]
    fn tapping_a_switch_while_braking_and_looking_around() {
        let mut c = Controls::default();
        c.touch(0, Some(KeyS), Vec2::ZERO, TouchPhase::Started);
        c.touch(1, Some(ArrowLeft), Vec2::ZERO, TouchPhase::Started);
        c.touch(2, None, Vec2::ZERO, TouchPhase::Started);
        c.touch(2, None, Vec2::new(100., 50.), TouchPhase::Moved);
        let i = c.input();
        assert_eq!(i.brake, 1.);
        assert_eq!(i.turn, Some(Direction::Left));
        assert!(c.look.x.abs() > 0.05);
        c.clear();
        assert_eq!(c.input().brake, 0.);
        assert_eq!(c.look, Vec2::ZERO);
    }
}
#[cfg(not(target_os = "android"))]
use sdl3::{
    gamepad::{Axis, Button, Gamepad},
    joystick::JoystickId,
};
#[cfg(not(target_os = "android"))]
use std::collections::HashMap;
#[cfg(not(target_os = "android"))]
impl Controls {
    fn controller_button(button: Button, paused: bool) -> Option<KeyCode> {
        use KeyCode::*;
        Some(match (button, paused) {
            (Button::North, _) => KeyC,
            (Button::South, true) => Enter,
            (Button::East, true) => Escape,
            (Button::RightShoulder, true) => Tab,
            (Button::DPadUp, true) => ArrowUp,
            (Button::DPadDown, true) => ArrowDown,
            (Button::DPadLeft, true) => ArrowLeft,
            (Button::DPadRight, true) => ArrowRight,
            (Button::South, false) => Space,
            (Button::West, false) => KeyB,
            (Button::Back, false) => KeyR,
            (Button::LeftShoulder, false) => F3,
            (Button::RightShoulder, false) => KeyT,
            (Button::DPadLeft, false) => ArrowLeft,
            (Button::DPadUp, false) => ArrowUp,
            (Button::DPadRight, false) => ArrowRight,
            _ => return None,
        })
    }
    fn axis(axis: Axis, v: i16) -> f32 {
        let d = if matches!(axis, Axis::TriggerRight | Axis::TriggerLeft) {
            0.025
        } else {
            0.14
        };
        let raw = f32::from(v) / 32767.;
        raw.signum() * ((raw.abs() - d) / (1. - d)).clamp(0., 1.)
    }
}

#[cfg(not(target_os = "android"))]
pub struct Pad {
    system: sdl3::GamepadSubsystem,
    pump: sdl3::EventPump,
    devices: HashMap<JoystickId, Gamepad>,
    active: Option<JoystickId>,
    horn_source: Option<JoystickId>,
}

#[cfg(not(target_os = "android"))]
impl Pad {
    pub fn open(sdl: &sdl3::Sdl) -> anyhow::Result<Self> {
        let system = sdl.gamepad()?;
        let pump = sdl.event_pump()?;
        let mut pad = Self {
            system,
            pump,
            devices: HashMap::new(),
            active: None,
            horn_source: None,
        };
        pad.connect();
        Ok(pad)
    }
    fn connect(&mut self) {
        self.devices.retain(|_, pad| pad.connected());
        for id in self.system.gamepads().unwrap_or_default() {
            if let std::collections::hash_map::Entry::Vacant(slot) = self.devices.entry(id)
                && let Ok(pad) = self.system.open(id)
            {
                println!("Controller · {}", pad.name().unwrap_or_default());
                slot.insert(pad);
            }
        }
    }
    pub fn restore_focus(&mut self, c: &mut Controls) {
        // Gerätewechsel übernehmen, während der Abwesenheit aufgelaufene Befehle verwerfen.
        let _ = self.update(c, 0.);
    }
    pub fn update(&mut self, c: &mut Controls, dt: f32) -> Vec<KeyCode> {
        let mut actions = Vec::new();
        let mut buttons = Vec::new();
        let mut paused = c.paused;
        use sdl3::event::Event;
        let mut refresh = false;
        for event in self.pump.poll_iter() {
            match event {
                Event::GamepadAdded { .. } => {
                    refresh = true;
                    c.pad = true;
                }
                Event::GamepadRemoved { .. } => refresh = true,
                Event::GamepadAxisMotion {
                    which, axis, value, ..
                } if axis != Axis::LeftY && Controls::axis(axis, value).abs() > 0. => {
                    self.active = Some(which);
                }
                Event::GamepadButtonDown { which, button, .. } => {
                    self.active = Some(which);
                    c.pad = true;
                    // SDL meldet gleichzeitig gedrückte Tasten teils vor Start.
                    if button == Button::Start {
                        paused = !paused;
                        actions.push(KeyCode::KeyP);
                    } else {
                        buttons.push((which, button));
                    }
                }
                _ => {}
            }
        }
        for (which, button) in buttons {
            // Nur ein im Fahrbetrieb gedrücktes B darf die Glocke auslösen.
            if button == Button::East {
                self.horn_source = (!paused).then_some(which);
            }
            // Ein letzter Tastendruck im Menü darf beim Fortsetzen die Fahrt nicht neu starten.
            if c.paused
                && !paused
                && matches!(button, Button::Back | Button::DPadLeft | Button::DPadRight)
            {
                continue;
            }
            if let Some(key) = Controls::controller_button(button, paused) {
                actions.push(key);
            }
        }
        if refresh {
            self.connect();
            if self
                .active
                .is_some_and(|id| !self.devices.contains_key(&id))
            {
                self.active = None;
                c.look = Vec2::ZERO;
                c.paused |= c.pad;
                c.pad = false;
                actions.clear();
            }
            c.pad &= !self.devices.is_empty();
        }
        c.stick = Input::default();
        c.horn = false;
        if let Some(pad) = self.active.and_then(|id| self.devices.get(&id)) {
            let value = |axis| Controls::axis(axis, pad.axis(axis));
            c.stick.throttle = value(Axis::TriggerRight);
            c.stick.brake = value(Axis::TriggerLeft);

            let d = Vec2::new(value(Axis::RightX), value(Axis::RightY));
            if d != Vec2::ZERO {
                c.look = d * Vec2::new(2.2, 0.65);
            } else if c.pad {
                c.look *= (-dt * 6.).exp();
            }
            c.horn = self.horn_source == self.active && pad.button(Button::East);
            if c.stick.throttle > 0. || c.stick.brake > 0. || d != Vec2::ZERO {
                c.pad = true;
            }
        }
        actions
    }
}
