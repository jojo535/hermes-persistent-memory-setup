<# 
.Hermes Persistent Memory Setup - Windows PowerShell Installer
Run as Administrator: irm https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.ps1 | iex
#>

#Requires -RunAsAdministrator

$ErrorActionPreference = "Stop"

$SKILL_NAME = "hermes-persistent-memory-setup"
$SKILL_DIR = "$env:LOCALAPPDATA\hermes\skills\$SKILL_NAME"
$REPO_URL = "https://github.com/sudosonic/hermes-persistent-memory-setup.git"
$HERMES_HOME = $env:HERMES_HOME ?? "$env:LOCALAPPDATA\hermes"

function Write-Color {
    param([string]$Message, [ConsoleColor]$Color = "White")
    Write-Host $Message -ForegroundColor $Color
}

function Check-Prereqs {
    Write-Color "🔍 Checking prerequisites..." -Color Cyan
    
    # Check Hermes
    if (-not (Get-Command hermes -ErrorAction SilentlyContinue)) {
        Write-Color "❌ Hermes Agent not found. Install first: https://hermes-agent.nousresearch.com/docs/" -Color Red
        exit 1
    }
    $hermesVersion = hermes --version 2>$null
    Write-Color "✅ Hermes Agent found: $hermesVersion" -Color Green
    
    # Check Python
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        Write-Color "❌ Python not found in PATH" -Color Red
        exit 1
    }
    $pythonVersion = python --version 2>&1
    Write-Color "✅ Python: $pythonVersion" -Color Green
    
    # Check git
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Color "❌ git not found in PATH" -Color Red
        exit 1
    }
    Write-Color "✅ git found" -Color Green
    
    # Check Hermes home
    if (-not (Test-Path $HERMES_HOME)) {
        Write-Color "⚠️  Hermes home not found at $HERMES_HOME, creating..." -Color Yellow
        New-Item -ItemType Directory -Path $HERMES_HOME -Force | Out-Null
    }
    Write-Color "✅ Hermes home: $HERMES_HOME" -Color Green
}

function Clone-Skill {
    Write-Color "📦 Setting up skill directory..." -Color Cyan
    
    if (Test-Path $SKILL_DIR) {
        Write-Color "Skill exists, updating..." -Color Yellow
        Set-Location $SKILL_DIR
        git pull origin main
    } else {
        Write-Color "Cloning skill..." -Color Cyan
        git clone $REPO_URL $SKILL_DIR
        Set-Location $SKILL_DIR
    }
    Write-Color "✅ Skill ready at $SKILL_DIR" -Color Green
}

function Setup-Database {
    Write-Color "🗄️  Setting up persistent memory database..." -Color Cyan
    Set-Location $SKILL_DIR
    python scripts/setup_memory.py
    Write-Color "✅ Database initialized" -Color Green
}

function Install-WindowsService {
    Write-Color "⚙️  Installing capture daemon as Windows Service (24/7 background capture)..." -Color Cyan
    
    try {
        python -m scripts.conversation_capture install_service
        Write-Color "✅ Capture daemon installed as Windows Service" -Color Green
        Write-Color "   Check status: Get-Service hermes-capture" -Color Cyan
        Write-Color "   Start: Start-Service hermes-capture" -Color Cyan
        Write-Color "   Logs: Event Viewer -> Applications and Services Logs -> hermes-capture" -Color Cyan
    } catch {
        Write-Color "❌ Failed to install Windows service: $_" -Color Red
        Write-Color "   Run manually: python -m conversation_capture.daemon" -Color Yellow
    }
}

function Show-Config {
    Write-Color "" 
    Write-Color "╔═══════════════════════════════════════════════════════════════════════╗" -Color Blue
    Write-Color "║                    REQUIRED CONFIGURATION                            ║" -Color Blue
    Write-Color "╚═══════════════════════════════════════════════════════════════════════╝" -Color Blue
    Write-Color ""
    
    Write-Color "Add the following to your $HERMES_HOME\.env:" -Color Cyan
    Write-Color "----------------------------------------" -Color Yellow
    Get-Content "$SKILL_DIR\templates\.env.example" | ForEach-Object { Write-Color $_ -Color White }
    Write-Color "----------------------------------------" -Color Yellow
    Write-Color ""
    
    Write-Color "Add the following to your $HERMES_HOME\config.yaml:" -Color Cyan
    Write-Color "----------------------------------------" -Color Yellow
    Get-Content "$SKILL_DIR\templates\config_additions.yaml" | ForEach-Object { Write-Color $_ -Color White }
    Write-Color "----------------------------------------" -Color Yellow
}

function Create-Personality {
    Write-Color ""
    Write-Color "📝 Create personality files? (agent.md, soul.md)" -Color Cyan
    $response = Read-Host "Create example personality files? [y/N]"
    
    if ($response -match "^[Yy]$") {
        if (-not (Test-Path "$HERMES_HOME\agent.md")) {
            Copy-Item "$SKILL_DIR\templates\agent.md.example" "$HERMES_HOME\agent.md"
            Write-Color "✅ Created $HERMES_HOME\agent.md" -Color Green
        } else {
            Write-Color "agent.md already exists, skipping" -Color Yellow
        }
        
        if (-not (Test-Path "$HERMES_HOME\soul.md")) {
            Copy-Item "$SKILL_DIR\templates\soul.md.example" "$HERMES_HOME\soul.md"
            Write-Color "✅ Created $HERMES_HOME\soul.md" -Color Green
        } else {
            Write-Color "soul.md already exists, skipping" -Color Yellow
        }
    }
}

function Verify-Install {
    Write-Color ""
    Write-Color "🧪 Running verification..." -Color Cyan
    Set-Location $SKILL_DIR
    $result = python scripts/test_persistence.py
    
    if ($LASTEXITCODE -eq 0) {
        Write-Color "✅ All verification tests passed!" -Color Green
    } else {
        Write-Color "❌ Some tests failed. Check output above." -Color Red
    }
}

# Main
Write-Color "╔═══════════════════════════════════════════════════════════════════════╗" -Color Blue
Write-Color "║     Hermes Persistent Memory Setup - Windows PowerShell Installer    ║" -Color Blue
Write-Color "╚═══════════════════════════════════════════════════════════════════════╝" -Color Blue
Write-Color ""

Check-Prereqs
Clone-Skill
Setup-Database
Install-WindowsService
Show-Config
Create-Personality
Verify-Install

Write-Color ""
Write-Color "╔═══════════════════════════════════════════════════════════════════════╗" -Color Blue
Write-Color "║                        🎉 INSTALLATION COMPLETE!                      ║" -Color Blue
Write-Color "╚═══════════════════════════════════════════════════════════════════════╝" -Color Blue
Write-Color ""

Write-Color "Next steps:" -Color Green
Write-Color "  1. Edit $HERMES_HOME\.env with the values shown above" -Color Cyan
Write-Color "  2. Edit $HERMES_HOME\config.yaml with the additions shown above" -Color Cyan
Write-Color "  3. Restart Hermes gateway from a SEPARATE terminal (PowerShell/CMD):" -Color Cyan
Write-Color "     hermes gateway restart" -Color Yellow
Write-Color ""
Write-Color "Then test:" -Color Cyan
Write-Color "  • Send a message in Telegram/TUI" -Color White
Write-Color "  • Run: python -c \"from conversation_capture import ConversationCapture; c=ConversationCapture(); print(c.get_stats())\"" -Color Yellow
Write-Color ""
Write-Color "Documentation: $SKILL_DIR\README.md" -Color Cyan
Write-Color "Full docs: $SKILL_DIR\SKILL.md" -Color Cyan