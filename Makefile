# Development level: how to build, test, package and install the extension.
UUID      := theme-my-gnome@augvic
SRC       := theme_my_gnome
BUILD     := build/$(SRC)
DIST      := dist
INSTALL   := $(HOME)/.local/share/gnome-shell/extensions/$(UUID)
DOMAIN    := theme-my-gnome
PO_DIR    := $(SRC)/po
POT       := $(PO_DIR)/$(DOMAIN).pot

.PHONY: all build test typecheck pot po pack install uninstall enable disable clean logs

all: build

node_modules:
	npm install

test: build
	gjs -m tests/run.js

typecheck: node_modules
	npx tsc --noEmit

build: node_modules
	rm -rf $(BUILD)
	npx tsc
	cp $(SRC)/metadata.json $(BUILD)/
	cp $(SRC)/stylesheet.css $(BUILD)/
	cp $(SRC)/backends/gnome_shell_theme/overview.css.in $(SRC)/backends/gnome_shell_theme/shell.css.in $(BUILD)/backends/gnome_shell_theme/
	cp $(SRC)/environment/login_screen_helper/theme-my-gnome-login-screen.sh $(BUILD)/environment/login_screen_helper/
	cp -r $(SRC)/icons $(BUILD)/
	cp -r $(SRC)/qt_theme $(BUILD)/
	mkdir -p $(BUILD)/schemas
	cp $(SRC)/schemas/*.gschema.xml $(BUILD)/schemas/
	glib-compile-schemas $(BUILD)/schemas
	@for po in $(PO_DIR)/*.po; do \
		[ -f "$$po" ] || continue; \
		lang=$$(basename $$po .po); \
		mkdir -p $(BUILD)/locale/$$lang/LC_MESSAGES; \
		msgfmt --check -o $(BUILD)/locale/$$lang/LC_MESSAGES/$(DOMAIN).mo $$po || exit 1; \
	done

# Extract every _('…') string from the sources into the translation template.
pot:
	mkdir -p $(PO_DIR)
	xgettext --no-wrap --from-code=UTF-8 --language=JavaScript --keyword=_ --keyword=N_ --keyword=ngettext:1,2 --add-comments=Translators: \
		--package-name="Theme My GNOME" --msgid-bugs-address="https://github.com/augvic/theme-my-gnome/issues" \
		--output=$(POT) $$(find $(SRC) -name '*.ts' | sort)

# Bring every translation up to date with the template (new strings appear untranslated).
po: pot
	@for po in $(PO_DIR)/*.po; do [ -f "$$po" ] && msgmerge --update --no-wrap --backup=none --quiet $$po $(POT); done; true

pack: build
	mkdir -p $(DIST)
	cd $(BUILD) && zip -qr ../../$(DIST)/$(UUID).shell-extension.zip .
	@echo "Package: $(DIST)/$(UUID).shell-extension.zip"

install: build
	rm -rf $(INSTALL)
	mkdir -p $(INSTALL)
	cp -r $(BUILD)/. $(INSTALL)/
	@echo "Installed to $(INSTALL). Log out and back in (Wayland), then run: make enable"

uninstall:
	rm -rf $(INSTALL)

enable:
	gnome-extensions enable $(UUID)

disable:
	gnome-extensions disable $(UUID)

logs:
	journalctl -f -o cat /usr/bin/gnome-shell | grep --line-buffered -i 'theme-my-gnome'

clean:
	rm -rf build $(DIST)
