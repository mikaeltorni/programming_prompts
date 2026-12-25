//! Monitor layout and the staggered window positions on one monitor.

use crate::trace;
use regex::Regex;
use std::sync::LazyLock;

/// Preferred window size in pixels.
const WINDOW: (i64, i64) = (1100, 700);
/// Offset between two neighbouring windows.
const CASCADE_STEP: i64 = 56;

/// A connected monitor line printed by `xrandr`.
static CONNECTED: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?m)^(\S+)\s+connected(?:\s+primary)?\s+(\d+)x(\d+)\+(\d+)\+(\d+)").expect("valid pattern")
});

/// A named monitor and the screen area it shows.
#[derive(Debug, PartialEq)]
pub struct Monitor {
    pub name: String,
    pub area: Rect,
}

/// A screen area in pixels.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Rect {
    pub x: i64,
    pub y: i64,
    pub width: i64,
    pub height: i64,
}

/// Read the connected monitors.
///
/// Parameters: text - `xrandr --current` output.
///
/// Returns: the monitors in printed order.
pub fn parse_monitors(text: &str) -> Vec<Monitor> {
    trace!("parse_monitors bytes={}", text.len());
    let result: Vec<Monitor> = CONNECTED
        .captures_iter(text)
        .filter_map(|line| {
            let pixels = |group: usize| line[group].parse().ok();
            let area = Rect { width: pixels(2)?, height: pixels(3)?, x: pixels(4)?, y: pixels(5)? };
            Some(Monitor { name: line[1].to_owned(), area })
        })
        .collect();
    trace!("parse_monitors result={result:?}");
    result
}

/// Find the monitor showing a point, or the one whose centre is nearest.
///
/// Parameters: monitors - connected monitors; x, y - point.
///
/// Returns: the monitor, or None without monitors.
pub fn monitor_at(monitors: &[Monitor], x: i64, y: i64) -> Option<&Monitor> {
    trace!("monitor_at monitors={} x={x} y={y}", monitors.len());
    let shows = |area: &Rect| {
        (area.x..area.x + area.width).contains(&x) && (area.y..area.y + area.height).contains(&y)
    };
    // Doubled coordinates keep half-pixel centres exact.
    let distance = |area: &Rect| {
        (2 * (x - area.x) - area.width).pow(2) + (2 * (y - area.y) - area.height).pow(2)
    };
    let result = monitors
        .iter()
        .find(|monitor| shows(&monitor.area))
        .or_else(|| monitors.iter().min_by_key(|monitor| distance(&monitor.area)));
    trace!("monitor_at result={result:?}");
    result
}

/// Lay out normal-sized windows in a staggered row.
///
/// Parameters: monitor - monitor area; count - number of windows.
///
/// Returns: one area per window.
pub fn cascade(monitor: Rect, count: usize) -> Vec<Rect> {
    trace!("cascade monitor={monitor:?} count={count}");
    let axis = |origin: i64, length: i64, wanted: i64, least: i64| {
        let size = wanted.min((length - 80).max(least));
        let last = origin + (length - size - 16).max(0);
        let first = (origin + 48).min(last);
        (size, first, (last - first).max(CASCADE_STEP))
    };
    let (width, left, span_x) = axis(monitor.x, monitor.width, WINDOW.0, 640);
    let (height, top, span_y) = axis(monitor.y, monitor.height, WINDOW.1, 400);
    let result: Vec<Rect> = (0_i64..)
        .take(count)
        .map(|index| index * CASCADE_STEP)
        .map(|offset| Rect { x: left + offset % span_x, y: top + offset % span_y, width, height })
        .collect();
    trace!("cascade result={result:?}");
    result
}

#[cfg(test)]
mod tests {
    use super::{Rect, cascade, monitor_at, parse_monitors};

    /// Three monitors, one of them rotated.
    const XRANDR: &str = "Screen 0: minimum 8 x 8, current 6000 x 5006, maximum 32767 x 32767
HDMI-0 connected 2160x3840+3840+1166 right (normal left inverted right x axis y axis) 632mm x 360mm
DP-0 connected 3840x2160+0+0 (normal left inverted right x axis y axis) 600mm x 340mm
DP-4 connected primary 3840x2160+0+2160 (normal left inverted right x axis y axis) 700mm x 390mm
HDMI-1 disconnected (normal left inverted right x axis y axis)
";

    /// Check that a point picks its monitor, or the nearest one.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn points_pick_their_monitor() {
        println!("parameters=none");
        let monitors = parse_monitors(XRANDR);
        assert_eq!(monitors.len(), 3);
        assert_eq!(monitors[0].area, Rect { x: 3840, y: 1166, width: 2160, height: 3840 });
        for (x, y, expected) in
            [(1920, 3200, "DP-4"), (100, 100, "DP-0"), (4000, 2000, "HDMI-0"), (3840, 0, "DP-0"), (-9, 4400, "DP-4")]
        {
            assert_eq!(monitor_at(&monitors, x, y).unwrap().name, expected, "{x},{y}");
        }
        assert_eq!(monitor_at(&[], 0, 0), None);
        println!("None");
    }

    /// Check that staggered windows keep a normal size and stay on the monitor.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn windows_stay_on_the_monitor() {
        println!("parameters=none");
        let large = Rect { x: 0, y: 2160, width: 3840, height: 2160 };
        let windows = cascade(large, 60);
        assert_eq!(windows[0], Rect { x: 48, y: 2208, width: 1100, height: 700 });
        assert_eq!(windows[1], Rect { x: 104, y: 2264, width: 1100, height: 700 });
        for window in &windows {
            assert!(window.x >= 0 && window.x + 1100 <= 3840, "{window:?}");
            assert!(window.y >= 2160 && window.y + 700 <= 4320, "{window:?}");
        }
        let small = cascade(Rect { x: 0, y: 0, width: 800, height: 600 }, 1);
        assert_eq!(small, [Rect { x: 48, y: 48, width: 720, height: 520 }]);
        assert!(cascade(large, 0).is_empty());
        println!("None");
    }
}
