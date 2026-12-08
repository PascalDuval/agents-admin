"""Script Windows de la mise à jour quotidienne (J21) : vérifications sans l'exécuter."""

from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "maj_quotidienne.ps1"


def test_script_is_utf8_with_bom_and_shows_a_window_only_on_problems():
    data = SCRIPT.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")  # sinon PowerShell 5.1 lit mal les accents
    text = data.decode("utf-8-sig")
    assert '"agent_admin.maj"' in text and '"--e2e"' in text
    assert "derniere_execution.log" in text and "UTF8Encoding($true)" in text
    assert "if ($code -ne 0)" in text and "MessageBox]::Show" in text
    assert "exit $code" in text
    assert "DATABASE_URL" not in text and "MISTRAL_API_KEY" not in text
