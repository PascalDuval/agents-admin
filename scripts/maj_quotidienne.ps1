# Mise à jour quotidienne des fiches (J21), lancée par le Planificateur de tâches Windows.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\maj_quotidienne.ps1          # tous les jours
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\maj_quotidienne.ps1 -E2e     # le 1er dimanche du mois (J25)
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\maj_quotidienne.ps1 -Zip <archive> -DryRun  # essai
#
# Écrit la sortie dans data\maj\derniere_execution.log (UTF-8) et affiche une fenêtre seulement si le code de
# sortie n'est pas 0 (1 = erreur technique, 2 = alerte à regarder). Fichier enregistré en UTF-8 avec BOM : sans
# lui, Windows PowerShell 5.1 lit mal les accents.
param(
    [switch]$E2e,
    [switch]$DryRun,
    [string]$Zip = ""
)

$depot = Split-Path -Parent $PSScriptRoot
Set-Location $depot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"

$dossier = Join-Path $depot "data\maj"
New-Item -ItemType Directory -Force -Path $dossier | Out-Null
$journal = Join-Path $dossier "derniere_execution.log"

# J25 (décision de Pascal, 15/12/2026) : l'évaluation de bout en bout (≈ 1 $) une fois par mois seulement, le
# 1er dimanche (jours 1 à 7). Les autres dimanches, rien : la mise à jour de 7 h a déjà tourné.
# À la main, à tout moment : uv run python -m agent_admin.maj --e2e
if ($E2e -and (Get-Date).Day -gt 7) {
    $ligne = "Évaluation du dimanche sautée le $((Get-Date).ToString('dd/MM/yyyy')) : une fois par mois (1er dimanche)."
    [System.IO.File]::WriteAllLines($journal, [string[]]@($ligne), (New-Object System.Text.UTF8Encoding($true)))
    exit 0
}

$arguments = @("run", "python", "-m", "agent_admin.maj")
if ($E2e) { $arguments += "--e2e" }
if ($DryRun) { $arguments += "--dry-run" }
if ($Zip -ne "") { $arguments += @("--zip", $Zip) }

$debut = Get-Date
try {
    $sortie = & uv @arguments 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
} catch {
    $sortie = @("Impossible de lancer uv : $($_.Exception.Message)")
    $code = 1
}

$entete = "Mise à jour des fiches du $($debut.ToString('dd/MM/yyyy HH:mm')) - code de sortie $code"
$lignes = @($entete, "") + $sortie
[System.IO.File]::WriteAllLines($journal, [string[]]$lignes, (New-Object System.Text.UTF8Encoding($true)))

if ($code -ne 0) {
    $resume = ($sortie | Select-Object -Last 4) -join "`n"
    if ($code -eq 2) { $titre = "Mes démarches : mise à jour à regarder" } else { $titre = "Mes démarches : mise à jour impossible" }
    $message = "$resume`n`nJournal : $journal`nRapport du jour : dossier $dossier"
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show($message, $titre, "OK", "Warning") | Out-Null
}
exit $code
