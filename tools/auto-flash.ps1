<#
.SYNOPSIS
    1-Klick Auto-Flasher + Backup-Sync für GP2040-CE (RP2040 & RP2350)
.EXAMPLE
    .\tools\auto-flash.ps1 -BoardFilter "FlatboxRev4"
    .\tools\auto-flash.ps1 -BoardFilter "Haute42COSMOX" -MacrosOnly
    .\tools\auto-flash.ps1 -BoardFilter "Pico2W" -FlashNukePath ".\tools\flash_nuke.uf2"
#>
[CmdletBinding()]
param(
    [string]$Repo           = "dirtybeatz/gp2040-und-makro-studio-",
    [string]$BoardFilter    = "",
    [string]$BaseUrl        = "http://192.168.7.1",
    [string]$BackupRoot     = ".\backups",
    [string]$DownloadDir    = ".\downloads",
    [string]$LocalUf2       = "",
    [string]$FlashNukePath  = "",
    [switch]$IncludePublished,
    [switch]$AutoBootsel,
    [switch]$MacrosOnly,
    [switch]$SkipBackup,
    [switch]$SkipRestore
)

$ErrorActionPreference = "Stop"

# --- Endpoint-Mapping (GET -> POST) ---
$AllEndpoints = @(
    @{ Name = "gamepad";     Get = "getGamepadOptions";    Set = "setGamepadOptions" }
    @{ Name = "pins";        Get = "getPinMappings";       Set = "setPinMappings" }
    @{ Name = "profiles";    Get = "getProfileOptions";    Set = "setProfileOptions" }
    @{ Name = "display";     Get = "getDisplayOptions";    Set = "setDisplayOptions" }
    @{ Name = "leds";        Get = "getLedOptions";        Set = "setLedOptions" }
    @{ Name = "theme";       Get = "getCustomTheme";       Set = "setCustomTheme" }
    @{ Name = "addons";      Get = "getAddonsOptions";     Set = "setAddonsOptions" }
    @{ Name = "peripherals"; Get = "getPeripheralOptions"; Set = "setPeripheralOptions" }
    @{ Name = "macros";      Get = "getMacroAddonOptions"; Set = "setMacroAddonOptions" }
    @{ Name = "splash";      Get = "getSplashImage";       Set = "setSplashImage" }
)

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "  [OK]   $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }

function Test-Prerequisites {
    if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) {
        throw "curl.exe nicht gefunden (ab Windows 10 1803 vorinstalliert)."
    }
    if (-not $LocalUf2) {
        if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
            throw "GitHub CLI (gh) ist nicht installiert. Installiere es via: winget install GitHub.cli"
        }
        & gh auth status 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "GitHub CLI ist nicht angemeldet. Bitte zuerst 'gh auth login' ausfuehren."
        }
    }
}

function Test-Uf2Magic([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $fullPath = (Get-Item -LiteralPath $Path).FullName
    $bytes = [System.IO.File]::ReadAllBytes($fullPath)
    if ($bytes.Length -lt 512) { return $false }
    # UF2 Magic Start0: 0x0A324655 ("UF2\n" in Little Endian)
    return ($bytes[0] -eq 0x55 -and $bytes[1] -eq 0x46 -and $bytes[2] -eq 0x32 -and $bytes[3] -eq 0x0A)
}

function Invoke-WebConfigReboot([int]$BootMode) {
    # JSON ueber Stdin an curl.exe senden (vermeidet Quote-Stripping in Windows PowerShell 5.1)
    $payload = "{`"bootMode`":$BootMode}"
    $payload | & curl.exe --http1.1 -sS --max-time 5 -X POST `
        -H "Expect:" -H "Connection: close" -H "Content-Type: application/json" `
        --data-binary "@-" "$BaseUrl/api/reboot" -o NUL 2>$null
}

function Get-LatestReleaseUf2 {
    Write-Step "Suche neuestes Release-UF2 in $Repo ..."
    New-Item -ItemType Directory -Force -Path $DownloadDir | Out-Null

    $releasesRaw = & gh api "repos/$Repo/releases?per_page=20"
    if ($LASTEXITCODE -ne 0) { throw "Konnte Releases von $Repo nicht abrufen." }

    $releasesJson = ($releasesRaw -join "`n")
    $releases = @($releasesJson | ConvertFrom-Json)
    if (-not $IncludePublished) {
        $releases = @($releases | Where-Object { $_.draft -eq $true })
    }
    if ($releases.Count -eq 0) {
        throw "Kein passendes Draft-Release in $Repo gefunden (nutze -IncludePublished fuer normale Releases)."
    }

    # Neuestes Release mit passenden .uf2-Assets waehlen
    $chosenRelease = $null
    $uf2Assets     = @()
    foreach ($rel in ($releases | Sort-Object created_at -Descending)) {
        $assets = @($rel.assets | Where-Object { $_.name -like "*.uf2" })
        if ($BoardFilter) {
            $assets = @($assets | Where-Object { $_.name -like "*$BoardFilter*" })
        }
        if ($assets.Count -gt 0) {
            $chosenRelease = $rel
            $uf2Assets     = $assets
            break
        }
    }

    if (-not $chosenRelease) {
        throw "Kein .uf2-Asset mit Filter '$BoardFilter' in den letzten Releases von $Repo gefunden."
    }

    $asset = $null
    if ($uf2Assets.Count -eq 1) {
        $asset = $uf2Assets[0]
    } else {
        Write-Host "Mehrere .uf2-Dateien in '$($chosenRelease.name)' gefunden:" -ForegroundColor Yellow
        for ($i = 0; $i -lt $uf2Assets.Count; $i++) {
            Write-Host "  [$i] $($uf2Assets[$i].name) ($([math]::Round($uf2Assets[$i].size / 1KB, 1)) KB)"
        }
        while ($null -eq $asset) {
            $pick = Read-Host "Nummer waehlen (0-$($uf2Assets.Count - 1))"
            $idx = 0
            if ([int]::TryParse($pick, [ref]$idx) -and $idx -ge 0 -and $idx -lt $uf2Assets.Count) {
                $asset = $uf2Assets[$idx]
            } else {
                Write-Warn "Ungueltige Eingabe '$pick'. Bitte Zahl zwischen 0 und $($uf2Assets.Count - 1) eingeben."
            }
        }
    }

    $outPath = Join-Path $DownloadDir $asset.name
    Write-Host "  Lade '$($asset.name)' aus Release '$($chosenRelease.name)' ..."
    $token = ((& gh auth token) -join "").Trim()

    & curl.exe -fsSL `
        -H "Authorization: Bearer $token" `
        -H "Accept: application/octet-stream" `
        -o $outPath `
        "https://api.github.com/repos/$Repo/releases/assets/$($asset.id)"

    if ($LASTEXITCODE -ne 0 -or -not (Test-Uf2Magic $outPath)) {
        Remove-Item -Force -ErrorAction SilentlyContinue $outPath
        throw "Download fehlgeschlagen oder Datei ist keine gueltige UF2-Firmware."
    }

    Write-Ok "UF2 verifiziert: $outPath ($([math]::Round((Get-Item $outPath).Length / 1KB, 1)) KB)"
    return (Resolve-Path $outPath).Path
}

function Wait-ForWebConfig([int]$TimeoutSec = 120) {
    Write-Host "  Warte auf WebConfig unter $BaseUrl (S2 beim Anstecken oder S2+B3+B4 fuer 5s) ..."
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        & curl.exe --http1.1 -sS --fail --max-time 2 -H "Connection: close" "$BaseUrl/api/getGamepadOptions" -o NUL 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Ok "WebConfig erreichbar."
            return
        }
        Start-Sleep -Milliseconds 700
    }
    throw "Timeout: $BaseUrl war innerhalb von $TimeoutSec Sekunden nicht erreichbar."
}

function Backup-ControllerConfig([string]$Tag) {
    Write-Step "Ziehe Backup von $BaseUrl ..."
    Wait-ForWebConfig

    $stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
    $safeTag = if ($Tag) { "_$($Tag -replace '[^a-zA-Z0-9_-]', '')" } else { "" }
    $dir = Join-Path $BackupRoot "$stamp$safeTag"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null

    $saved = 0
    foreach ($ep in $AllEndpoints) {
        $outFile = Join-Path $dir "$($ep.Name).json"
        & curl.exe --http1.1 -sS --fail --max-time 15 `
            -H "Connection: close" `
            -o $outFile `
            "$BaseUrl/api/$($ep.Get)" 2>$null

        if ($LASTEXITCODE -eq 0 -and (Test-Path $outFile) -and (Get-Item $outFile).Length -gt 2) {
            try {
                Get-Content -Raw -Path $outFile | ConvertFrom-Json | Out-Null
                Write-Ok "Gesichert: $($ep.Name).json ($([math]::Round((Get-Item $outFile).Length / 1KB, 1)) KB)"
                $saved++
            } catch {
                Remove-Item -Force -ErrorAction SilentlyContinue $outFile
                Write-Warn "Ungueltiges JSON uebersprungen: $($ep.Get)"
            }
        } else {
            Remove-Item -Force -ErrorAction SilentlyContinue $outFile
            Write-Warn "Nicht verfuegbar (uebersprungen): $($ep.Get)"
        }
        Start-Sleep -Milliseconds 120
    }

    if ($saved -eq 0) {
        throw "Kein einziger Backup-Endpunkt konnte gesichert werden. Abbruch vor dem Flashen!"
    }
    return (Resolve-Path $dir).Path
}

function Find-BootselDrive {
    $disks = Get-CimInstance Win32_LogicalDisk -Filter "DriveType=2" -ErrorAction SilentlyContinue
    foreach ($d in $disks) {
        if ($d.VolumeName -in @("RPI-RP2", "RP2350")) {
            $root = "$($d.DeviceID)\"
            if (Test-Path (Join-Path $root "INFO_UF2.TXT")) {
                return [PSCustomObject]@{ Root = $root; Label = $d.VolumeName }
            }
        }
    }
    return $null
}

function Wait-ForBootselDrive([int]$TimeoutSec = 120) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $drv = Find-BootselDrive
        if ($drv) { return $drv }
        Start-Sleep -Milliseconds 400
    }
    throw "Timeout: Kein RPI-RP2 oder RP2350 Laufwerk erkannt."
}

function Copy-Uf2ToBoard([string]$Uf2Path, [string]$Label = "Firmware") {
    Write-Host "  Warte auf RPI-RP2 / RP2350 Laufwerk fuer $Label ..."
    $drv = Wait-ForBootselDrive
    Write-Ok "Laufwerk erkannt: $($drv.Root) ($($drv.Label))"

    $dest = Join-Path $drv.Root (Split-Path $Uf2Path -Leaf)
    Write-Host "  Flashe $(Split-Path $Uf2Path -Leaf) -> $($drv.Root) ..."
    try {
        Copy-Item -Path $Uf2Path -Destination $dest -Force
    } catch {
        # RP2040/RP2350 trennt das Massenspeicher-Laufwerk direkt beim Abschluss des Schreibens
        Start-Sleep -Seconds 1
        if (Find-BootselDrive) { throw "Fehler beim Kopieren auf $($drv.Root): $_" }
    }

    # Warten bis Laufwerk verschwindet (Reboot bestaetigt)
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Date) -lt $deadline) {
        if (-not (Find-BootselDrive)) {
            Write-Ok "$Label erfolgreich geflasht (Controller startet neu)."
            return
        }
        Start-Sleep -Milliseconds 400
    }
    Write-Warn "Laufwerk ist noch sichtbar - pruefe ob der Flash abgeschlossen wurde."
}

function Restore-ControllerConfig([string]$BackupDir) {
    Write-Step "Spiele Backup aus '$BackupDir' zurueck ..."
    Wait-ForWebConfig -TimeoutSec 180

    $targets = if ($MacrosOnly) {
        @($AllEndpoints | Where-Object { $_.Name -eq "macros" })
    } else {
        $AllEndpoints
    }

    foreach ($ep in $targets) {
        $inFile = Join-Path $BackupDir "$($ep.Name).json"
        if (-not (Test-Path $inFile)) { continue }

        & curl.exe --http1.1 -sS --fail --max-time 25 `
            -X POST `
            -H "Expect:" `
            -H "Connection: close" `
            -H "Content-Type: application/json" `
            --data-binary "@$inFile" `
            "$BaseUrl/api/$($ep.Set)" -o NUL

        if ($LASTEXITCODE -eq 0) {
            Write-Ok "Wiederhergestellt: $($ep.Name).json -> $($ep.Set)"
        } else {
            Write-Warn "Fehler bei $($ep.Set) (ggf. geaendertes Schema/Slot-Limit)."
        }
        # Kurze Pause fuer RP2040/RP2350 Flash-EEPROM-Commit
        Start-Sleep -Milliseconds 300
    }

    Write-Host "  Starte Controller in den Gamepad-Modus neu ..."
    Invoke-WebConfigReboot -BootMode 0
    Write-Ok "Fertig! Backup liegt weiterhin archiviert unter: $BackupDir"
}

# ==================== HAUPTABLAUF ====================
Test-Prerequisites

$uf2File = if ($LocalUf2) {
    if (-not (Test-Uf2Magic $LocalUf2)) { throw "Lokale Datei ist keine gueltige UF2: $LocalUf2" }
    (Resolve-Path $LocalUf2).Path
} else {
    Get-LatestReleaseUf2
}

$backupDir = $null
if (-not $SkipBackup) {
    $backupDir = Backup-ControllerConfig -Tag $BoardFilter
}

if ($AutoBootsel -and -not (Find-BootselDrive)) {
    $shouldReboot = $true
    if ($SkipBackup) {
        # Bei -SkipBackup nur triggern, wenn WebConfig tatsaechlich erreichbar ist
        & curl.exe --http1.1 -sS --fail --max-time 2 -H "Connection: close" "$BaseUrl/api/getGamepadOptions" -o NUL 2>$null
        $shouldReboot = ($LASTEXITCODE -eq 0)
    }
    if ($shouldReboot) {
        Write-Step "Triggere BOOTSEL-Reboot ueber WebConfig ..."
        # bootMode 2 = BOOT_MODE_USB (BOOTSEL)
        Invoke-WebConfigReboot -BootMode 2
    }
}

if ($FlashNukePath) {
    if (-not (Test-Uf2Magic $FlashNukePath)) { throw "Ungueltige Flash-Nuke-Datei: $FlashNukePath" }
    Write-Step "Phase 1/2: Flash Nuke"
    Copy-Uf2ToBoard -Uf2Path (Resolve-Path $FlashNukePath).Path -Label "Flash Nuke"
    Start-Sleep -Seconds 2
}

Write-Step "Flashe Firmware"
Copy-Uf2ToBoard -Uf2Path $uf2File -Label (Split-Path $uf2File -Leaf)

if (-not $SkipRestore -and $backupDir) {
    Restore-ControllerConfig -BackupDir $backupDir
}
