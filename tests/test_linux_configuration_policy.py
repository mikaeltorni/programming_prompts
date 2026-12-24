"""Preserve the standalone Linux desktop policy contract."""

from pathlib import Path


LINUX_SKILL_PATH = (
    Path(__file__).resolve().parents[1]
    / "plugins"
    / "linux-desktop-configuration"
    / "skills"
    / "linux-configuration"
    / "SKILL.md"
)


def test_linux_configuration_skill_carries_the_desktop_rules():
    """Check that the policy owns the keyboard-free restart and setup rules.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    content = " ".join(LINUX_SKILL_PATH.read_text(encoding="utf-8").split())
    ssh_skill = LINUX_SKILL_PATH.parents[4] / "skills" / "ssh-vm" / "SKILL.md"
    ssh_content = ssh_skill.read_text(encoding="utf-8")

    assert '"$HOME/.local/bin/gnome-shell-reload"' in content
    assert "two short beeps and one long beep" in content
    assert "the only permitted way to restart the Shell" in content
    assert "Never call the `org.mtkstack.GnomeShellRestart` D-Bus method yourself" in content
    assert "without asking first" in content
    assert "Ctrl+Alt+F3" in content
    assert "org.mtkstack.GnomeShellRestart Restart" not in content
    assert "gnome_shell_reload" in content
    assert "xdotool key" not in content
    assert "linux-configuration" in ssh_content
    assert "Alt+F2" not in ssh_content
    assert "gnome-shell --replace" in content
    assert "## Clean Installation Compatibility" in LINUX_SKILL_PATH.read_text(encoding="utf-8")
    assert "## Root-Optional Installers (avoid sudo)" in LINUX_SKILL_PATH.read_text(
        encoding="utf-8"
    )
    print(None)
