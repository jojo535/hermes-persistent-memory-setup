#!/bin/bash
# Hermes Persistent Memory Setup - Linux/macOS/WSL Installer
# Run: curl -fsSL https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.sh | bash

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

SKILL_NAME="hermes-persistent-memory-setup"
SKILL_DIR="$HOME/.hermes/skills/$SKILL_NAME"
REPO_URL="https://github.com/sudosonic/hermes-persistent-memory-setup.git"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"

echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     Hermes Persistent Memory Setup - Linux/macOS/WSL Installer      ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════════════╝${NC}"
echo

# Check prerequisites
check_prereqs() {
    echo -e "${CYAN}🔍 Checking prerequisites...${NC}"
    
    # Check Hermes
    if ! command -v hermes &> /dev/null; then
        echo -e "${RED}❌ Hermes Agent not found. Install first: https://hermes-agent.nousresearch.com/docs/${NC}"
        exit 1
    fi
    echo -e "${GREEN}✅ Hermes Agent found: $(hermes --version 2>/dev/null || echo 'installed')${NC}"
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}❌ Python 3 not found${NC}"
        exit 1
    fi
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    echo -e "${GREEN}✅ Python $PYTHON_VERSION${NC}"
    
    # Check git
    if ! command -v git &> /dev/null; then
        echo -e "${RED}❌ git not found${NC}"
        exit 1
    fi
    echo -e "${GREEN}✅ git found${NC}"
    
    # Check Hermes home
    if [[ ! -d "$HERMES_HOME" ]]; then
        echo -e "${YELLOW}⚠️  Hermes home not found at $HERMES_HOME, will create${NC}"
        mkdir -p "$HERMES_HOME"
    fi
    echo -e "${GREEN}✅ Hermes home: $HERMES_HOME${NC}"
}

# Clone or update skill
clone_skill() {
    echo -e "${CYAN}📦 Setting up skill directory...${NC}"
    
    if [[ -d "$SKILL_DIR" ]]; then
        echo -e "${YELLOW}Skill exists, updating...${NC}"
        cd "$SKILL_DIR"
        git pull origin main
    else
        echo -e "${CYAN}Cloning skill...${NC}"
        git clone "$REPO_URL" "$SKILL_DIR"
        cd "$SKILL_DIR"
    fi
    echo -e "${GREEN}✅ Skill ready at $SKILL_DIR${NC}"
}

# Run database setup
setup_database() {
    echo -e "${CYAN}🗄️  Setting up persistent memory database...${NC}"
    cd "$SKILL_DIR"
    python3 scripts/setup_memory.py
    echo -e "${GREEN}✅ Database initialized${NC}"
}

# Install capture daemon as systemd service
install_systemd_service() {
    echo -e "${CYAN}⚙️  Install capture daemon as systemd service? (24/7 background capture)${NC}"
    read -p "Install as systemd service? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        if [[ $EUID -ne 0 ]]; then
            echo -e "${YELLOW}Need sudo for systemd install...${NC}"
            sudo cp "$SKILL_DIR/templates/hermes-capture.service" /etc/systemd/system/
            sudo systemctl daemon-reload
            sudo systemctl enable --now hermes-capture
        else
            cp "$SKILL_DIR/templates/hermes-capture.service" /etc/systemd/system/
            systemctl daemon-reload
            systemctl enable --now hermes-capture
        fi
        echo -e "${GREEN}✅ Capture daemon installed as systemd service${NC}"
        echo -e "${CYAN}   Check status: systemctl status hermes-capture${NC}"
        echo -e "${CYAN}   View logs: journalctl -u hermes-capture -f${NC}"
    else
        echo -e "${YELLOW}Skipping systemd service. Run manually: python -m conversation_capture.daemon${NC}"
    fi
}

# Show config additions
show_config() {
    echo
    echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║                    REQUIRED CONFIGURATION                            ║${NC}"
    echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════════════╝${NC}"
    echo
    echo -e "${CYAN}Add the following to your $HERMES_HOME/.env:${NC}"
    echo -e "${YELLOW}----------------------------------------${NC}"
    cat "$SKILL_DIR/templates/.env.example"
    echo -e "${YELLOW}----------------------------------------${NC}"
    echo
    echo -e "${CYAN}Add the following to your $HERMES_HOME/config.yaml:${NC}"
    echo -e "${YELLOW}----------------------------------------${NC}"
    cat "$SKILL_DIR/templates/config_additions.yaml"
    echo -e "${YELLOW}----------------------------------------${NC}"
}

# Create personality files
create_personality() {
    echo
    echo -e "${CYAN}📝 Create personality files? (agent.md, soul.md)${NC}"
    read -p "Create example personality files? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        if [[ ! -f "$HERMES_HOME/agent.md" ]]; then
            cp "$SKILL_DIR/templates/agent.md.example" "$HERMES_HOME/agent.md"
            echo -e "${GREEN}✅ Created $HERMES_HOME/agent.md${NC}"
        else
            echo -e "${YELLOW}agent.md already exists, skipping${NC}"
        fi
        
        if [[ ! -f "$HERMES_HOME/soul.md" ]]; then
            cp "$SKILL_DIR/templates/soul.md.example" "$HERMES_HOME/soul.md"
            echo -e "${GREEN}✅ Created $HERMES_HOME/soul.md${NC}"
        else
            echo -e "${YELLOW}soul.md already exists, skipping${NC}"
        fi
    fi
}

# Final verification
verify_install() {
    echo
    echo -e "${CYAN}🧪 Running verification...${NC}"
    cd "$SKILL_DIR"
    python3 scripts/test_persistence.py
    
    if [[ $? -eq 0 ]]; then
        echo -e "${GREEN}✅ All verification tests passed!${NC}"
    else
        echo -e "${RED}❌ Some tests failed. Check output above.${NC}"
    fi
}

# Main
main() {
    check_prereqs
    clone_skill
    setup_database
    install_systemd_service
    show_config
    create_personality
    verify_install
    
    echo
    echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║                        🎉 INSTALLATION COMPLETE!                      ║${NC}"
    echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════════════╝${NC}"
    echo
    echo -e "${GREEN}Next steps:${NC}"
    echo -e "  1. ${CYAN}Edit $HERMES_HOME/.env${NC} with the values shown above"
    echo -e "  2. ${CYAN}Edit $HERMES_HOME/config.yaml${NC} with the additions shown above"
    echo -e "  3. ${CYAN}Restart Hermes gateway from a SEPARATE terminal:${NC}"
    echo -e "     ${YELLOW}hermes gateway restart${NC}"
    echo
    echo -e "${CYAN}Then test:${NC}"
    echo -e "  • Send a message in Telegram/TUI"
    echo -e "  • Run: ${YELLOW}python -c \"from conversation_capture import ConversationCapture; c=ConversationCapture(); print(c.get_stats())\"${NC}"
    echo
    echo -e "${CYAN}Documentation: $SKILL_DIR/README.md${NC}"
    echo -e "${CYAN}Full docs: $SKILL_DIR/SKILL.md${NC}"
}

main "$@"