#!/bin/sh
# chameleon-login-screen: applies the user's appearance to the login screen.
#
# Written by Chameleon (https://github.com/augvic/chameleon). It runs as root through pkexec, and once the user
# allows it, without a password. So it trusts none of its arguments: every value is checked against a strict
# pattern, it writes only the files named below, it generates their contents itself, and it reads the user's own
# files (the background image, icon and cursor themes, and fonts) with that user's permissions.
#
#   chameleon-login-screen version
#   chameleon-login-screen apply --manager gdm|sddm|lightdm-gtk|lightdm-slick|regreet
#       --accent '#rrggbb' --accent-foreground '#rrggbb' --gnome-accent NAME
#       [--image FILE] [--sddm-theme NAME] [--cursor-theme NAME --cursor-size N]
#       [--icon-theme NAME] [--font-name FONT | --sddm-font QFONT]
#       [--copy-icon-theme FOLDER]... [--copy-font FILE]... [--color-scheme light|dark]
#       [--sddm-colors | --gtk-colors] [--gdm-colors BACKGROUND,SURFACE,ENTRY,ENTRY-HOVER,TEXT,DIM-TEXT]
#   --sddm-colors reads a KDE color scheme from standard input, --gtk-colors GTK named colors (@define-color lines).
#   chameleon-login-screen uninstall
set -eu
umask 022
HELPER_VERSION=4
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
NL='
'
INSTALLED_HELPER=/usr/local/libexec/chameleon-login-screen
POLKIT_RULE=/etc/polkit-1/rules.d/50-chameleon-login-screen.rules
NAME_PATTERN='[A-Za-z0-9][A-Za-z0-9._+-]{0,127}'
COLOR_PATTERN='#[0-9A-Fa-f]{6}'
GNOME_ACCENTS='blue|teal|green|yellow|orange|red|pink|purple|slate'
MAX_IMAGE_BYTES=104857600
MAX_THEME_BYTES=209715200
MAX_FONT_BYTES=67108864
MAX_COLORS_BYTES=65536

fail() {
    printf 'chameleon-login-screen: %s\n' "$*" >&2
    exit 1
}

matches() {
    case "$1" in *"$NL"* | "") return 1 ;; esac
    printf '%s\n' "$1" | grep -Eq "^($2)\$"
}

# As root it always works on the real system, for the user pkexec names. Unprivileged it works on a scratch copy of
# a system, for Chameleon's tests.
if [ "$(id -u)" -eq 0 ]; then
    ROOT=""
    CALLER="${PKEXEC_UID:-}"
    matches "$CALLER" '[0-9]+' || fail "must be started through pkexec"
else
    ROOT="${CHAMELEON_SYSTEM_ROOT:-}"
    [ -n "$ROOT" ] || fail "must run as root"
    CALLER="$(id -u)"
fi

is_root() {
    [ -z "$ROOT" ]
}

# passwd_field USER-OR-UID FIELD: a field of the user's passwd entry, empty when there is none.
passwd_field() {
    if is_root; then
        getent passwd "$1" | cut -d: -f"$2"
    elif [ -f "$ROOT/etc/passwd" ]; then
        awk -F: -v who="$1" -v field="$2" '$1 == who || $3 == who { print $field; exit }' "$ROOT/etc/passwd"
    fi
}

# as_user USER COMMAND...: runs the command with that user's permissions only.
as_user() {
    who="$1"
    shift
    if is_root; then
        setpriv --reuid="$(passwd_field "$who" 3)" --regid="$(passwd_field "$who" 4)" --init-groups -- "$@"
    else
        "$@"
    fi
}

as_caller() {
    if is_root; then
        setpriv --reuid="$CALLER" --regid="$(passwd_field "$CALLER" 4)" --init-groups -- "$@"
    else
        "$@"
    fi
}

# greeter_home USER: where the login screen's user keeps its settings.
greeter_home() {
    home="$(passwd_field "$1" 6)"
    case "$home" in /?*) printf '%s%s\n' "$ROOT" "$home" ;; *) printf '%s/var/lib/%s\n' "$ROOT" "$1" ;; esac
}

# write_file PATH: replaces a root-owned file with stdin, all at once.
write_file() {
    mkdir -p "$(dirname "$1")"
    temporary="$(mktemp "$1.XXXXXX")"
    cat >"$temporary"
    chmod 644 "$temporary"
    mv -f "$temporary" "$1"
}

# write_user_file USER PATH: writes stdin to a file in a service user's home, as that user.
write_user_file() {
    as_user "$1" sh -c 'mkdir -p "$(dirname "$1")" && cat >"$1"' write_user_file "$2"
}

# ini_set FILE SECTION KEY VALUE: sets one key, keeping every other line of the file as it is.
ini_set() {
    [ -f "$1" ] || write_file "$1" </dev/null
    temporary="$(mktemp "$1.XXXXXX")"
    CHAMELEON_INI_VALUE="$4" awk -v section="$2" -v key="$3" '
        BEGIN { value = ENVIRON["CHAMELEON_INI_VALUE"] }
        function header(line) { sub(/^[ \t]*\[/, "", line); sub(/\][ \t]*(#.*)?$/, "", line); return line }
        function is_key(line) { sub(/^[ \t]*/, "", line); return index(line, key) == 1 && substr(line, length(key) + 1) ~ /^[ \t]*=/ }
        /^[ \t]*\[.*\][ \t]*(#.*)?$/ {
            if (inside && !done) { print key "=" value; done = 1 }
            inside = (header($0) == section)
            print
            next
        }
        inside && is_key($0) { if (!done) { print key "=" value; done = 1 } next }
        { print }
        END {
            if (inside && !done) { print key "=" value; done = 1 }
            if (!done) { if (NR) print ""; print "[" section "]"; print key "=" value }
        }' "$1" >"$temporary"
    cat "$temporary" >"$1"
    rm -f "$temporary"
}

ini_get() {
    [ -f "$1" ] || return 1
    awk -v section="$2" -v key="$3" '
        /^[ \t]*\[/ { inside = ($0 ~ "^[ \t]*\\[" section "\\][ \t]*$"); next }
        inside && $0 ~ "^[ \t]*" key "[ \t]*=" {
            sub(/^[^=]*=[ \t]*/, ""); sub(/[ \t]*$/, ""); value = $0; found = 1
        }
        END { if (found) print value; else exit 1 }' "$1"
}

escape_backslashes() {
    printf '%s' "$1" | sed 's/\\/\\\\/g'
}

# css_block FILE: puts stdin in Chameleon's marked block of a stylesheet, keeping the rest of it.
css_block() {
    block="$(cat)"
    [ -f "$1" ] || write_file "$1" </dev/null
    temporary="$(mktemp "$1.XXXXXX")"
    awk '
        $0 == "/* >>> chameleon >>> */" { skipping = 1; next }
        $0 == "/* <<< chameleon <<< */" { skipping = 0; next }
        !skipping { lines[++count] = $0 }
        END {
            while (count > 0 && lines[count] == "") count--
            for (line = 1; line <= count; line++) print lines[line]
            if (count) print ""
        }' "$1" >"$temporary"
    printf '/* >>> chameleon >>> */\n%s\n/* <<< chameleon <<< */\n' "$block" >>"$temporary"
    cat "$temporary" >"$1"
    rm -f "$temporary"
}

# read_gtk_colors: the scheme's GTK colors from standard input, only "@define-color name #rrggbb;" lines and one
# ":root { --name: #rrggbb; ... }" rule, so nothing else can reach a stylesheet the login screen loads.
read_gtk_colors() {
    colors="$(head -c "$((MAX_COLORS_BYTES + 1))")"
    [ "${#colors}" -le "$MAX_COLORS_BYTES" ] || fail "the GTK colors are too long"
    if printf '%s\n' "$colors" | grep -Evq '^(@define-color [a-z_]+ #[0-9A-Fa-f]{6};|:root \{( --[a-z0-9-]+: #[0-9A-Fa-f]{6};)+ \}|)$'; then
        fail "the GTK colors are not plain named colors"
    fi
    printf '%s\n' "$colors"
}

gtk3_rules() {
    printf '@define-color theme_selected_bg_color %s;\n@define-color theme_selected_fg_color %s;\n' "$ACCENT" "$ACCENT_FOREGROUND"
    printf '@define-color accent_color %s;\n@define-color accent_bg_color %s;\n@define-color accent_fg_color %s;\n' "$ACCENT" "$ACCENT" "$ACCENT_FOREGROUND"
}

gtk4_rules() {
    printf '@define-color accent_color %s;\n@define-color accent_bg_color %s;\n@define-color accent_fg_color %s;\n' "$ACCENT" "$ACCENT" "$ACCENT_FOREGROUND"
    printf '@define-color theme_selected_bg_color %s;\n' "$ACCENT"
    printf ':root { --accent-color: %s; --accent-bg-color: %s; --accent-fg-color: %s; }' "$ACCENT" "$ACCENT" "$ACCENT_FOREGROUND"
}

# install_image: copies the user's picture, read with the user's permissions, to the system backgrounds folder.
install_image() {
    folder="$ROOT/usr/share/backgrounds/chameleon"
    mkdir -p "$folder"
    temporary="$(mktemp "$folder/.login.XXXXXX")"
    as_caller head -c "$((MAX_IMAGE_BYTES + 1))" -- "$IMAGE" >"$temporary" || {
        rm -f "$temporary"
        fail "cannot read the login screen image"
    }
    if [ "$(wc -c <"$temporary")" -gt "$MAX_IMAGE_BYTES" ]; then
        rm -f "$temporary"
        fail "the login screen image is larger than 100 MB"
    fi
    signature="$(head -c 12 "$temporary" | od -An -tx1 | tr -d ' \n')"
    case "$signature" in
        89504e470d0a1a0a*) extension=png ;;
        ffd8ff*) extension=jpg ;;
        52494646????????57454250) extension=webp ;;
        *)
            rm -f "$temporary"
            fail "the login screen image must be a PNG, JPEG or WebP picture"
            ;;
    esac
    chmod 644 "$temporary"
    for old in "$folder"/login.*; do
        [ "$old" = "$folder/login.$extension" ] || rm -f "$old"
    done
    mv -f "$temporary" "$folder/login.$extension"
    IMAGE_TARGET="${folder#"$ROOT"}/login.$extension"
}

# copy_icon_theme FOLDER: an icon or cursor theme copied where the login screen can read it.
copy_icon_theme() {
    name="$(basename "$1")"
    matches "$name" "$NAME_PATTERN" || fail "invalid icon theme folder: $1"
    icons="$ROOT/usr/share/icons"
    target="$icons/$name"
    # Never replaces a theme the system installed: only an earlier copy made here.
    if [ -e "$target" ] && [ ! -f "$target/.chameleon-copy" ]; then
        return 0
    fi
    mkdir -p "$icons"
    work="$(mktemp -d "$icons/.chameleon.XXXXXX")"
    # Read as the user, links followed, so the copy holds only regular files the user can read anyway.
    { as_caller tar -C "$1" --hard-dereference --exclude=icon-theme.cache -chf - . || : >"$work/unreadable"; } |
        head -c "$((MAX_THEME_BYTES + 1))" >"$work/theme.tar"
    if [ -e "$work/unreadable" ]; then
        rm -rf "$work"
        fail "cannot read the icon theme $name"
    fi
    if [ "$(wc -c <"$work/theme.tar")" -gt "$MAX_THEME_BYTES" ]; then
        rm -rf "$work"
        fail "the icon theme $name is larger than 200 MB"
    fi
    # Reject special files before extraction. The archive must contain only directories and regular files.
    if ! tar --quoting-style=escape -tvf "$work/theme.tar" | awk '!/^[-d]/ { invalid = 1 } END { exit invalid }'; then
        rm -rf "$work"
        fail "the icon theme $name contains files that are not plain files"
    fi
    mkdir "$work/theme"
    if ! tar -C "$work/theme" --no-same-owner --no-same-permissions -xf "$work/theme.tar"; then
        rm -rf "$work"
        fail "cannot unpack the icon theme $name"
    fi
    chmod -R u=rwX,go=rX "$work/theme"
    : >"$work/theme/.chameleon-copy"
    rm -rf "$target"
    mv "$work/theme" "$target"
    rm -rf "$work"
}

# Read and inspect the font as the caller. A content hash confines writes to managed font files.
copy_font() (
    as_caller test -f "$1" || fail "the login screen font is not a regular file"
    folder="$ROOT/usr/local/share/fonts/chameleon-login"
    mkdir -p "$folder"
    temporary="$(mktemp "$folder/.font.XXXXXX")"
    trap 'rm -f "$temporary"' 0
    as_caller timeout 10 head -c "$((MAX_FONT_BYTES + 1))" -- "$1" >"$temporary" || fail "cannot read the login screen font"
    [ "$(wc -c <"$temporary")" -le "$MAX_FONT_BYTES" ] || fail "the login screen font is larger than 64 MB"
    case "$(head -c 4 "$temporary" | od -An -tx1 | tr -d ' \n')" in
        00010000|74727565) extension=ttf ;;
        4f54544f) extension=otf ;;
        74746366) extension=ttc ;;
        *) fail "the login screen font must be a TrueType or OpenType font" ;;
    esac
    digest="$(sha256sum "$temporary")"
    target="$folder/${digest%% *}.$extension"
    if [ ! -f "$target" ]; then
        chmod 644 "$temporary"
        as_caller timeout 10 fc-scan "$temporary" >/dev/null || fail "cannot use the login screen font"
        mv -f "$temporary" "$target"
    fi
)

# GDM draws the login screen with GNOME Shell's built-in theme, which no setting recolors: the theme itself is rebuilt
# with the scheme's colors laid over its login and unlock rules. The original is kept beside it, and taken again
# whenever a GNOME Shell update replaces the rebuilt one.
THEME_RESOURCE="$ROOT/usr/share/gnome-shell/gnome-shell-theme.gresource"
THEME_BACKUP="$THEME_RESOURCE.chameleon-original"
THEME_STAMP="$ROOT/var/lib/chameleon/gdm-theme.sha256"
LOGIN_MARKER='/* >>> chameleon login >>> */'

hex_rgb() {
    printf '%d, %d, %d' "0x$(printf '%s' "$1" | cut -c2-3)" "0x$(printf '%s' "$1" | cut -c4-5)" "0x$(printf '%s' "$1" | cut -c6-7)"
}

# login_css: GNOME Shell's login screen rules, its neutral grays replaced by the scheme's colors. Kept inside GDM's
# login dialog: the lock screen of a session draws over the blurred wallpaper and keeps GNOME's own colors.
login_css() {
    IFS=, read -r bg surface entry entry_hover ink dim <<GDM_COLORS_END
$GDM_COLORS
GDM_COLORS_END
    shade=st-lighten
    [ "$SCHEME" != light ] || shade=st-darken
    sed -e "s/@BG_RGB@/$(hex_rgb "$bg")/g" -e "s/@SURFACE_RGB@/$(hex_rgb "$surface")/g" -e "s/@INK_RGB@/$(hex_rgb "$ink")/g" \
        -e "s/@BG@/$bg/g" -e "s/@SURFACE@/$surface/g" -e "s/@ENTRY_HOVER@/$entry_hover/g" -e "s/@ENTRY@/$entry/g" \
        -e "s/@INK@/$ink/g" -e "s/@DIM@/$dim/g" -e "s/@SHADE@/$shade/g" <<'CHAMELEON_LOGIN_CSS'
.login-dialog .login-dialog-button.next-button, .login-dialog .login-dialog-button.a11y-button, .login-dialog .login-dialog-button.cancel-button, .login-dialog .login-dialog-button.switch-user-button, .login-dialog .login-dialog-button.login-dialog-auth-menu-button, .login-dialog .login-dialog-button.login-dialog-session-list-button { color: @INK@; background-color: st-mix(@INK@, @SURFACE@, 9%); }
.login-dialog .login-dialog-button.next-button:focus, .login-dialog .login-dialog-button.a11y-button:focus, .login-dialog .login-dialog-button.cancel-button:focus, .login-dialog .login-dialog-button.switch-user-button:focus, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:focus, .login-dialog .login-dialog-button.login-dialog-session-list-button:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), st-mix(@INK@, @SURFACE@, 9%), 5%); }
.login-dialog .login-dialog-button.next-button:focus:hover, .login-dialog .login-dialog-button.a11y-button:focus:hover, .login-dialog .login-dialog-button.cancel-button:focus:hover, .login-dialog .login-dialog-button.switch-user-button:focus:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:focus:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 4%), 5%); }
.login-dialog .login-dialog-button.next-button:hover, .login-dialog .login-dialog-button.a11y-button:hover, .login-dialog .login-dialog-button.cancel-button:hover, .login-dialog .login-dialog-button.switch-user-button:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:hover { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 4%); }
.login-dialog .login-dialog-button.next-button:insensitive, .login-dialog .login-dialog-button.a11y-button:insensitive, .login-dialog .login-dialog-button.cancel-button:insensitive, .login-dialog .login-dialog-button.switch-user-button:insensitive, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:insensitive, .login-dialog .login-dialog-button.login-dialog-session-list-button:insensitive { color: st-transparentize(#ffffff, 0.5); background-color: st-darken(st-mix(@INK@, @SURFACE@, 9%), 3%); }
.login-dialog .login-dialog-button.next-button:selected, .login-dialog .login-dialog-button.a11y-button:selected, .login-dialog .login-dialog-button.cancel-button:selected, .login-dialog .login-dialog-button.switch-user-button:selected, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:selected, .login-dialog .login-dialog-button.login-dialog-session-list-button:selected, .login-dialog .login-dialog-button.next-button:active, .login-dialog .login-dialog-button.a11y-button:active, .login-dialog .login-dialog-button.cancel-button:active, .login-dialog .login-dialog-button.switch-user-button:active, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active, .login-dialog .login-dialog-button.login-dialog-session-list-button:active { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%); }
.login-dialog .login-dialog-button.next-button:selected:hover, .login-dialog .login-dialog-button.a11y-button:selected:hover, .login-dialog .login-dialog-button.cancel-button:selected:hover, .login-dialog .login-dialog-button.switch-user-button:selected:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:selected:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:selected:hover, .login-dialog .login-dialog-button.next-button:active:hover, .login-dialog .login-dialog-button.a11y-button:active:hover, .login-dialog .login-dialog-button.cancel-button:active:hover, .login-dialog .login-dialog-button.switch-user-button:active:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:active:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 4%); }
.login-dialog .login-dialog-button.next-button:selected:focus, .login-dialog .login-dialog-button.a11y-button:selected:focus, .login-dialog .login-dialog-button.cancel-button:selected:focus, .login-dialog .login-dialog-button.switch-user-button:selected:focus, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:selected:focus, .login-dialog .login-dialog-button.login-dialog-session-list-button:selected:focus, .login-dialog .login-dialog-button.next-button:active:focus, .login-dialog .login-dialog-button.a11y-button:active:focus, .login-dialog .login-dialog-button.cancel-button:active:focus, .login-dialog .login-dialog-button.switch-user-button:active:focus, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active:focus, .login-dialog .login-dialog-button.login-dialog-session-list-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 5%); }
.login-dialog .login-dialog-button.next-button:checked, .login-dialog .login-dialog-button.a11y-button:checked, .login-dialog .login-dialog-button.cancel-button:checked, .login-dialog .login-dialog-button.switch-user-button:checked, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%); }
.login-dialog .login-dialog-button.next-button:checked:hover, .login-dialog .login-dialog-button.a11y-button:checked:hover, .login-dialog .login-dialog-button.cancel-button:checked:hover, .login-dialog .login-dialog-button.switch-user-button:checked:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%), 4%); }
.login-dialog .login-dialog-button.next-button:checked:active, .login-dialog .login-dialog-button.a11y-button:checked:active, .login-dialog .login-dialog-button.cancel-button:checked:active, .login-dialog .login-dialog-button.switch-user-button:checked:active, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked:active, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked:active { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%), 9%); }
.login-dialog .flat.login-dialog-button.next-button, .login-dialog .flat.login-dialog-button.a11y-button, .login-dialog .flat.login-dialog-button.cancel-button, .login-dialog .flat.login-dialog-button.switch-user-button, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button { color: @INK@; background-color: @SURFACE@; }
.login-dialog .flat.login-dialog-button.next-button:focus, .login-dialog .flat.login-dialog-button.a11y-button:focus, .login-dialog .flat.login-dialog-button.cancel-button:focus, .login-dialog .flat.login-dialog-button.switch-user-button:focus, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:focus, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), rgba(@SURFACE_RGB@, 0.25), 5%); }
.login-dialog .flat.login-dialog-button.next-button:focus:hover, .login-dialog .flat.login-dialog-button.a11y-button:focus:hover, .login-dialog .flat.login-dialog-button.cancel-button:focus:hover, .login-dialog .flat.login-dialog-button.switch-user-button:focus:hover, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:focus:hover, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@SURFACE@, 7%), 5%); }
.login-dialog .flat.login-dialog-button.next-button:hover, .login-dialog .flat.login-dialog-button.a11y-button:hover, .login-dialog .flat.login-dialog-button.cancel-button:hover, .login-dialog .flat.login-dialog-button.switch-user-button:hover, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:hover, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:hover { color: @INK@; background-color: @SHADE@(@SURFACE@, 7%); }
.login-dialog .flat.login-dialog-button.next-button:insensitive, .login-dialog .flat.login-dialog-button.a11y-button:insensitive, .login-dialog .flat.login-dialog-button.cancel-button:insensitive, .login-dialog .flat.login-dialog-button.switch-user-button:insensitive, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:insensitive, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:insensitive { color: st-transparentize(#ffffff, 0.5); background-color: @SURFACE@; }
.login-dialog .flat.login-dialog-button.next-button:selected, .login-dialog .flat.login-dialog-button.a11y-button:selected, .login-dialog .flat.login-dialog-button.cancel-button:selected, .login-dialog .flat.login-dialog-button.switch-user-button:selected, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:selected, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:selected, .login-dialog .flat.login-dialog-button.next-button:active, .login-dialog .flat.login-dialog-button.a11y-button:active, .login-dialog .flat.login-dialog-button.cancel-button:active, .login-dialog .flat.login-dialog-button.switch-user-button:active, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:active, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:active { color: @INK@; background-color: @SHADE@(@SURFACE@, 9%); }
.login-dialog .flat.login-dialog-button.next-button:selected:hover, .login-dialog .flat.login-dialog-button.a11y-button:selected:hover, .login-dialog .flat.login-dialog-button.cancel-button:selected:hover, .login-dialog .flat.login-dialog-button.switch-user-button:selected:hover, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:selected:hover, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:selected:hover, .login-dialog .flat.login-dialog-button.next-button:active:hover, .login-dialog .flat.login-dialog-button.a11y-button:active:hover, .login-dialog .flat.login-dialog-button.cancel-button:active:hover, .login-dialog .flat.login-dialog-button.switch-user-button:active:hover, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:active:hover, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:active:hover { background-color: @SHADE@(@SHADE@(@SURFACE@, 9%), 7%); }
.login-dialog .flat.login-dialog-button.next-button:selected:focus, .login-dialog .flat.login-dialog-button.a11y-button:selected:focus, .login-dialog .flat.login-dialog-button.cancel-button:selected:focus, .login-dialog .flat.login-dialog-button.switch-user-button:selected:focus, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:selected:focus, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:selected:focus, .login-dialog .flat.login-dialog-button.next-button:active:focus, .login-dialog .flat.login-dialog-button.a11y-button:active:focus, .login-dialog .flat.login-dialog-button.cancel-button:active:focus, .login-dialog .flat.login-dialog-button.switch-user-button:active:focus, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:active:focus, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@SURFACE@, 9%), 5%); }
.login-dialog .flat.login-dialog-button.next-button:checked, .login-dialog .flat.login-dialog-button.a11y-button:checked, .login-dialog .flat.login-dialog-button.cancel-button:checked, .login-dialog .flat.login-dialog-button.switch-user-button:checked, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:checked, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:checked { color: @INK@; background-color: @SHADE@(@SURFACE@, 8%); }
.login-dialog .flat.login-dialog-button.next-button:checked:hover, .login-dialog .flat.login-dialog-button.a11y-button:checked:hover, .login-dialog .flat.login-dialog-button.cancel-button:checked:hover, .login-dialog .flat.login-dialog-button.switch-user-button:checked:hover, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:checked:hover, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:checked:hover { background-color: @SHADE@(@SHADE@(@SURFACE@, 8%), 7%); }
.login-dialog .flat.login-dialog-button.next-button:checked:active, .login-dialog .flat.login-dialog-button.a11y-button:checked:active, .login-dialog .flat.login-dialog-button.cancel-button:checked:active, .login-dialog .flat.login-dialog-button.switch-user-button:checked:active, .login-dialog .flat.login-dialog-button.login-dialog-auth-menu-button:checked:active, .login-dialog .flat.login-dialog-button.login-dialog-session-list-button:checked:active { background-color: @SHADE@(@SHADE@(@SURFACE@, 8%), 9%); }
.login-dialog .default.login-dialog-button.next-button:focus:hover, .login-dialog .default.login-dialog-button.a11y-button:focus:hover, .login-dialog .default.login-dialog-button.cancel-button:focus:hover, .login-dialog .default.login-dialog-button.switch-user-button:focus:hover, .login-dialog .default.login-dialog-button.login-dialog-auth-menu-button:focus:hover, .login-dialog .default.login-dialog-button.login-dialog-session-list-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(-st-accent-color, 4%), 5%); }
.login-dialog .default.login-dialog-button.next-button:active:focus, .login-dialog .default.login-dialog-button.a11y-button:active:focus, .login-dialog .default.login-dialog-button.cancel-button:active:focus, .login-dialog .default.login-dialog-button.switch-user-button:active:focus, .login-dialog .default.login-dialog-button.login-dialog-auth-menu-button:active:focus, .login-dialog .default.login-dialog-button.login-dialog-session-list-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(-st-accent-color, 9%), 5%); }
.login-dialog .login-dialog-prompt-entry { background-color: @ENTRY@; color: rgba(@INK_RGB@, 0.7); }
.login-dialog .login-dialog-prompt-entry:hover { background-color: @ENTRY_HOVER@; color: @INK@; }
.login-dialog .login-dialog-prompt-entry:focus { box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @ENTRY@, 5%); color: @INK@; }
.login-dialog .login-dialog-prompt-entry:insensitive { background-color: @SURFACE@; color: rgba(@INK_RGB@, 0.5); }
.login-dialog .login-dialog-prompt-entry StLabel.hint-text { color: rgba(@INK_RGB@, 0.7); }
.login-dialog .login-dialog-button.next-button, .login-dialog .login-dialog-button.a11y-button, .login-dialog .login-dialog-button.cancel-button, .login-dialog .login-dialog-button.switch-user-button, .login-dialog .login-dialog-button.login-dialog-auth-menu-button, .login-dialog .login-dialog-button.login-dialog-session-list-button { color: @INK@; background-color: st-mix(@INK@, @SURFACE@, 9%); }
.login-dialog .login-dialog-button.next-button:insensitive, .login-dialog .login-dialog-button.a11y-button:insensitive, .login-dialog .login-dialog-button.cancel-button:insensitive, .login-dialog .login-dialog-button.switch-user-button:insensitive, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:insensitive, .login-dialog .login-dialog-button.login-dialog-session-list-button:insensitive { color: st-transparentize(@INK@, 0.5); background-color: st-darken(st-mix(@INK@, @SURFACE@, 9%), 3%); }
.login-dialog .login-dialog-button.next-button:focus, .login-dialog .login-dialog-button.a11y-button:focus, .login-dialog .login-dialog-button.cancel-button:focus, .login-dialog .login-dialog-button.switch-user-button:focus, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:focus, .login-dialog .login-dialog-button.login-dialog-session-list-button:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), st-mix(@INK@, @SURFACE@, 9%), 5%); }
.login-dialog .login-dialog-button.next-button:focus:hover, .login-dialog .login-dialog-button.a11y-button:focus:hover, .login-dialog .login-dialog-button.cancel-button:focus:hover, .login-dialog .login-dialog-button.switch-user-button:focus:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:focus:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 4%), 5%); }
.login-dialog .login-dialog-button.next-button:hover, .login-dialog .login-dialog-button.a11y-button:hover, .login-dialog .login-dialog-button.cancel-button:hover, .login-dialog .login-dialog-button.switch-user-button:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:hover { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 4%); }
.login-dialog .login-dialog-button.next-button:active, .login-dialog .login-dialog-button.a11y-button:active, .login-dialog .login-dialog-button.cancel-button:active, .login-dialog .login-dialog-button.switch-user-button:active, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active, .login-dialog .login-dialog-button.login-dialog-session-list-button:active { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%); }
.login-dialog .login-dialog-button.next-button:active:hover, .login-dialog .login-dialog-button.a11y-button:active:hover, .login-dialog .login-dialog-button.cancel-button:active:hover, .login-dialog .login-dialog-button.switch-user-button:active:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:active:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 4%); }
.login-dialog .login-dialog-button.next-button:active:focus, .login-dialog .login-dialog-button.a11y-button:active:focus, .login-dialog .login-dialog-button.cancel-button:active:focus, .login-dialog .login-dialog-button.switch-user-button:active:focus, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:active:focus, .login-dialog .login-dialog-button.login-dialog-session-list-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 5%); }
.login-dialog .login-dialog-button.next-button:checked, .login-dialog .login-dialog-button.a11y-button:checked, .login-dialog .login-dialog-button.cancel-button:checked, .login-dialog .login-dialog-button.switch-user-button:checked, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%); }
.login-dialog .login-dialog-button.next-button:checked:hover, .login-dialog .login-dialog-button.a11y-button:checked:hover, .login-dialog .login-dialog-button.cancel-button:checked:hover, .login-dialog .login-dialog-button.switch-user-button:checked:hover, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked:hover, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%), 4%); }
.login-dialog .login-dialog-button.next-button:checked:active, .login-dialog .login-dialog-button.a11y-button:checked:active, .login-dialog .login-dialog-button.cancel-button:checked:active, .login-dialog .login-dialog-button.switch-user-button:checked:active, .login-dialog .login-dialog-button.login-dialog-auth-menu-button:checked:active, .login-dialog .login-dialog-button.login-dialog-session-list-button:checked:active { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 8%), 9%); }
#panel.login-screen .panel-button.screen-recording-indicator { color: @INK@; box-shadow: inset 0 0 0 100px #c01c28; }
#panel.login-screen .panel-button.screen-sharing-indicator { color: @INK@; box-shadow: inset 0 0 0 100px #ff7800; }
#panel.login-screen .panel-button { color: @INK@; }
#panel.login-screen .panel-button:focus, #panel.login-screen .panel-button:hover { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.17); }
#panel.login-screen .panel-button:active, #panel.login-screen .panel-button:checked { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.28); }
#panel.login-screen .panel-button:active:hover, #panel.login-screen .panel-button:checked:hover { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.32); }
#panel.login-screen .panel-button.clock-display { color: @INK@; }
#panel.login-screen .panel-button.clock-display:focus, #panel.login-screen .panel-button.clock-display:hover { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.17); }
#panel.login-screen .panel-button.clock-display:active, #panel.login-screen .panel-button.clock-display:checked { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.28); }
#panel.login-screen .panel-button.clock-display:active:hover, #panel.login-screen .panel-button.clock-display:checked:hover { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.32); }
#panel.login-screen .panel-button.clock-display:focus .clock, #panel.login-screen .panel-button.clock-display:hover .clock { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.17); }
#panel.login-screen .panel-button.clock-display:active .clock, #panel.login-screen .panel-button.clock-display:checked .clock { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.28); }
#panel.login-screen .panel-button.clock-display:active .clock:hover, #panel.login-screen .panel-button.clock-display:checked .clock:hover { box-shadow: inset 0 0 0 100px rgba(@INK_RGB@, 0.32); }
.login-dialog .background-app-item .login-dialog-button.next-button, .login-dialog .background-app-item .login-dialog-button.a11y-button, .login-dialog .background-app-item .login-dialog-button.cancel-button, .login-dialog .background-app-item .login-dialog-button.switch-user-button, .login-dialog .background-app-item .login-dialog-button.login-dialog-auth-menu-button, .login-dialog .background-app-item .login-dialog-button.login-dialog-session-list-button { background-color: rgba(@INK_RGB@, 0.13); }
.login-dialog .background-app-item .login-dialog-button.next-button:hover, .login-dialog .background-app-item .login-dialog-button.a11y-button:hover, .login-dialog .background-app-item .login-dialog-button.cancel-button:hover, .login-dialog .background-app-item .login-dialog-button.switch-user-button:hover, .login-dialog .background-app-item .login-dialog-button.login-dialog-auth-menu-button:hover, .login-dialog .background-app-item .login-dialog-button.login-dialog-session-list-button:hover { background-color: rgba(@INK_RGB@, 0.22); }
.login-dialog .background-app-item .login-dialog-button.next-button:active, .login-dialog .background-app-item .login-dialog-button.a11y-button:active, .login-dialog .background-app-item .login-dialog-button.cancel-button:active, .login-dialog .background-app-item .login-dialog-button.switch-user-button:active, .login-dialog .background-app-item .login-dialog-button.login-dialog-auth-menu-button:active, .login-dialog .background-app-item .login-dialog-button.login-dialog-session-list-button:active { background-color: rgba(@INK_RGB@, 0.31); }
.login-dialog .app-folder-dialog .login-dialog-button.next-button, .login-dialog .app-folder-dialog .login-dialog-button.a11y-button, .login-dialog .app-folder-dialog .login-dialog-button.cancel-button, .login-dialog .app-folder-dialog .login-dialog-button.switch-user-button, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-auth-menu-button, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-session-list-button { color: @INK@; background-color: st-mix(@INK@, @SURFACE@, 9%); }
.login-dialog .app-folder-dialog .login-dialog-button.next-button:hover, .login-dialog .app-folder-dialog .login-dialog-button.a11y-button:hover, .login-dialog .app-folder-dialog .login-dialog-button.cancel-button:hover, .login-dialog .app-folder-dialog .login-dialog-button.switch-user-button:hover, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-auth-menu-button:hover, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-session-list-button:hover { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 4%); }
.login-dialog .app-folder-dialog .login-dialog-button.next-button:active, .login-dialog .app-folder-dialog .login-dialog-button.a11y-button:active, .login-dialog .app-folder-dialog .login-dialog-button.cancel-button:active, .login-dialog .app-folder-dialog .login-dialog-button.switch-user-button:active, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-auth-menu-button:active, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-session-list-button:active { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%); }
.login-dialog .app-folder-dialog .login-dialog-button.next-button:active:hover, .login-dialog .app-folder-dialog .login-dialog-button.a11y-button:active:hover, .login-dialog .app-folder-dialog .login-dialog-button.cancel-button:active:hover, .login-dialog .app-folder-dialog .login-dialog-button.switch-user-button:active:hover, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-auth-menu-button:active:hover, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-session-list-button:active:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 4%); }
.login-dialog .app-folder-dialog .login-dialog-button.next-button:active:focus, .login-dialog .app-folder-dialog .login-dialog-button.a11y-button:active:focus, .login-dialog .app-folder-dialog .login-dialog-button.cancel-button:active:focus, .login-dialog .app-folder-dialog .login-dialog-button.switch-user-button:active:focus, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-auth-menu-button:active:focus, .login-dialog .app-folder-dialog .login-dialog-button.login-dialog-session-list-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @SURFACE@, 9%), 9%), 5%); }
.login-dialog .user-icon { background-color: rgba(@INK_RGB@, 0.05); color: @INK@; }
.login-dialog .user-icon.user-avatar { box-shadow: inset 0 0 0 1px rgba(@INK_RGB@, 0.1); }
.login-dialog { color: @INK@; }
.login-dialog .caps-lock-warning-label, .login-dialog .login-dialog-message-warning { color: @INK@; }
.login-dialog .login-dialog-auth-menu-button-popup .login-dialog-auth-menu-item-section-label { color: @INK@; }
.login-dialog .login-dialog-auth-menu-button-popup .login-dialog-auth-menu-item-icon { color: @INK@; }
.login-dialog .login-dialog-auth-menu-button-popup .login-dialog-auth-menu-item-box-name { color: @INK@; }
.login-dialog .login-dialog-auth-menu-button-popup .login-dialog-auth-menu-item-box-description { color: @INK@; }
.login-dialog .login-dialog-banner-view .login-dialog-banner { color: @DIM@; }
.login-dialog .login-dialog-message-hint, .login-dialog .login-dialog-message { color: @DIM@; }
.login-dialog .login-dialog-not-listed-button { color: @INK@; background-color: @BG@; }
.login-dialog .login-dialog-not-listed-button:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), rgba(@BG_RGB@, 0.25), 5%); }
.login-dialog .login-dialog-not-listed-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@BG@, 7%), 5%); }
.login-dialog .login-dialog-not-listed-button:hover { color: @INK@; background-color: @SHADE@(@BG@, 7%); }
.login-dialog .login-dialog-not-listed-button:active { color: @INK@; background-color: @SHADE@(@BG@, 9%); }
.login-dialog .login-dialog-not-listed-button:active:hover { background-color: @SHADE@(@SHADE@(@BG@, 9%), 7%); }
.login-dialog .login-dialog-not-listed-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@BG@, 9%), 5%); }
.login-dialog .login-dialog-auth-list-title, .login-dialog .login-dialog-auth-list-item { color: @INK@; background-color: @ENTRY@; }
.login-dialog .login-dialog-auth-list-title:selected, .login-dialog .login-dialog-auth-list-title:focus, .login-dialog .login-dialog-auth-list-item:selected, .login-dialog .login-dialog-auth-list-item:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @ENTRY@, 5%); }
.login-dialog .login-dialog-auth-list-title:selected:hover, .login-dialog .login-dialog-auth-list-title:focus:hover, .login-dialog .login-dialog-auth-list-item:selected:hover, .login-dialog .login-dialog-auth-list-item:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@ENTRY@, 4%), 5%); }
.login-dialog .login-dialog-auth-list-title:hover, .login-dialog .login-dialog-auth-list-item:hover { color: @INK@; background-color: @SHADE@(@ENTRY@, 4%); }
.login-dialog .login-dialog-auth-list-title:active, .login-dialog .login-dialog-auth-list-item:active { color: @INK@; background-color: @SHADE@(@ENTRY@, 9%); }
.login-dialog .login-dialog-auth-list-title:active:hover, .login-dialog .login-dialog-auth-list-item:active:hover { background-color: @SHADE@(@SHADE@(@ENTRY@, 9%), 4%); }
.login-dialog .login-dialog-auth-list-title:active:focus, .login-dialog .login-dialog-auth-list-item:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(@ENTRY@, 9%), 5%); }
.login-dialog .login-dialog-auth-list-title:insensitive, .login-dialog .login-dialog-auth-list-item:insensitive { color: st-transparentize(@INK@, 0.5); background-color: st-darken(@ENTRY@, 3%); }
.login-dialog .login-dialog-auth-list-title { background-color: rgba(@INK_RGB@, 0.02) !important; color: @INK@ !important; }
.login-dialog .login-dialog-auth-list-item-title { color: @INK@; }
.login-dialog .login-dialog-auth-list-item-subtitle { color: @DIM@; }
.login-dialog .login-dialog-item-icon { color: @INK@; }
.login-dialog .login-dialog-item-icon:hover { background-color: @SURFACE@; }
.login-dialog .login-dialog-item-icon-popup-box .login-dialog-item-icon-popup-labels > :first-child { color: @DIM@; }
.login-dialog .login-dialog-item-icon-popup-box .login-dialog-item-icon-popup-labels > :last-child { color: @INK@; }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item { color: @INK@; background-color: st-mix(@INK@, @BG@, 9%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:selected, .login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), st-mix(@INK@, @BG@, 9%), 5%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:selected:hover, .login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @BG@, 9%), 4%), 5%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:hover { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @BG@, 9%), 4%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:active { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @BG@, 9%), 9%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:active:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @BG@, 9%), 9%), 4%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @BG@, 9%), 9%), 5%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item:insensitive { color: st-transparentize(@INK@, 0.5); background-color: st-darken(st-mix(@INK@, @BG@, 9%), 3%); }
.login-dialog .login-dialog-user-list-view .login-dialog-user-list .login-dialog-user-list-item .login-dialog-timed-login-indicator { background-color: rgba(@INK_RGB@, 0.7); }
.login-dialog .login-button, .login-dialog .web-login-prompt-button { color: @INK@; background-color: st-mix(@INK@, @BG@, 9%); color: @INK@; }
.login-dialog .login-button:selected, .login-dialog .login-button:focus, .login-dialog .web-login-prompt-button:selected, .login-dialog .web-login-prompt-button:focus { color: @INK@; box-shadow: inset 0 0 0 2px st-transparentize(st-mix(-st-accent-color, #ffffff, 60%), 0.2) !important; background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), st-mix(@INK@, @BG@, 9%), 5%); }
.login-dialog .login-button:selected:hover, .login-dialog .login-button:focus:hover, .login-dialog .web-login-prompt-button:selected:hover, .login-dialog .web-login-prompt-button:focus:hover { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @BG@, 9%), 4%), 5%); }
.login-dialog .login-button:hover, .login-dialog .web-login-prompt-button:hover { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @BG@, 9%), 4%); }
.login-dialog .login-button:active, .login-dialog .web-login-prompt-button:active { color: @INK@; background-color: @SHADE@(st-mix(@INK@, @BG@, 9%), 9%); }
.login-dialog .login-button:active:hover, .login-dialog .web-login-prompt-button:active:hover { background-color: @SHADE@(@SHADE@(st-mix(@INK@, @BG@, 9%), 9%), 4%); }
.login-dialog .login-button:active:focus, .login-dialog .web-login-prompt-button:active:focus { background-color: st-mix(st-mix(-st-accent-color, #ffffff, 60%), @SHADE@(st-mix(@INK@, @BG@, 9%), 9%), 5%); }
.login-dialog .login-button:insensitive, .login-dialog .web-login-prompt-button:insensitive { color: st-transparentize(@INK@, 0.5); background-color: st-darken(st-mix(@INK@, @BG@, 9%), 3%); }
#lockDialogGroup { background-color: @BG@; }
.login-dialog .user-widget .user-widget-label { color: @INK@; }
.login-dialog .user-widget .user-icon { background-color: rgba(@INK_RGB@, 0.13); color: @INK@; }
CHAMELEON_LOGIN_CSS
}

apply_gdm_theme() {
    [ -n "$GDM_COLORS" ] && [ -f "$THEME_RESOURCE" ] || return 0
    if ! command -v glib-compile-resources >/dev/null || ! python3 -c 'from gi.repository import Gio' 2>/dev/null; then
        printf 'chameleon-login-screen: the login screen keeps its colors: glib-compile-resources or PyGObject is missing\n' >&2
        return 0
    fi
    current="$(sha256sum "$THEME_RESOURCE" | cut -d' ' -f1)"
    installed="$(cat "$THEME_STAMP" 2>/dev/null || true)"
    # Not the theme written here last time: GNOME Shell's own, from the package. That one becomes the original.
    if [ ! -f "$THEME_BACKUP" ] || [ "$current" != "$installed" ]; then
        cp -f "$THEME_RESOURCE" "$THEME_BACKUP"
    fi
    work="$(mktemp -d)"
    if ! python3 - "$THEME_BACKUP" "$work/theme" <<'CHAMELEON_EXTRACT'
import os
import sys
from xml.sax.saxutils import escape

from gi.repository import Gio

PREFIX = "/org/gnome/shell/theme/"
resource = Gio.Resource.load(sys.argv[1])
target = sys.argv[2]
files = []


def walk(path):
    for name in resource.enumerate_children(path, Gio.ResourceLookupFlags.NONE):
        if name.endswith("/"):
            walk(path + name)
            continue
        relative = (path + name)[len(PREFIX):]
        if relative.startswith("/") or ".." in relative.split("/"):
            sys.exit("unexpected path in the theme: " + relative)
        output = os.path.join(target, relative)
        os.makedirs(os.path.dirname(output), exist_ok=True)
        with open(output, "wb") as handle:
            handle.write(resource.lookup_data(path + name, Gio.ResourceLookupFlags.NONE).get_data())
        files.append(relative)


walk(PREFIX)
with open(os.path.join(target, "theme.gresource.xml"), "w", encoding="utf-8") as handle:
    handle.write('<?xml version="1.0" encoding="UTF-8"?>\n<gresources>\n  <gresource prefix="/org/gnome/shell/theme">\n')
    for relative in sorted(files):
        handle.write("    <file>" + escape(relative) + "</file>\n")
    handle.write("  </gresource>\n</gresources>\n")
CHAMELEON_EXTRACT
    then
        rm -rf "$work"
        fail "cannot read GNOME Shell's theme"
    fi
    for variant in dark light; do
        sheet="$work/theme/gnome-shell-$variant.css"
        [ -f "$sheet" ] || continue
        # An original taken while a rebuilt theme was in place already carries the rules: they are replaced.
        awk -v marker="$LOGIN_MARKER" '$0 == marker { exit } { print }' "$sheet" >"$sheet.clean"
        { cat "$sheet.clean"; printf '\n%s\n' "$LOGIN_MARKER"; login_css; } >"$sheet"
        rm -f "$sheet.clean"
    done
    if ! glib-compile-resources --sourcedir="$work/theme" --target="$work/theme.gresource" "$work/theme/theme.gresource.xml"; then
        rm -rf "$work"
        fail "cannot rebuild GNOME Shell's theme"
    fi
    chmod 644 "$work/theme.gresource"
    cp -f "$work/theme.gresource" "$THEME_RESOURCE.chameleon-new"
    mv -f "$THEME_RESOURCE.chameleon-new" "$THEME_RESOURCE"
    mkdir -p "$(dirname "$THEME_STAMP")"
    sha256sum "$THEME_RESOURCE" | cut -d' ' -f1 >"$THEME_STAMP"
    rm -rf "$work"
}

apply_gdm() {
    profile="$ROOT/etc/dconf/profile/gdm"
    source="$profile"
    [ -f "$source" ] || source="$ROOT/usr/share/dconf/profile/gdm"
    if [ ! -f "$source" ]; then
        printf 'user-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n' | write_file "$profile"
    elif ! grep -qx 'system-db:gdm' "$source"; then
        # Databases listed first win: the gdm user's own settings stay on top, GDM's defaults below.
        awk '{ print } /^user-db:/ && !added { print "system-db:gdm"; added = 1 } END { if (!added) print "system-db:gdm" }' "$source" |
            write_file "$profile"
    fi
    {
        printf "[org/gnome/desktop/interface]\naccent-color='%s'\n" "$GNOME_ACCENT"
        [ -z "$SCHEME" ] || printf "color-scheme='prefer-%s'\n" "$SCHEME"
        [ -z "$CURSOR" ] || printf "cursor-theme='%s'\ncursor-size=%s\n" "$CURSOR" "$CURSOR_SIZE"
        [ -z "$ICONS" ] || printf "icon-theme='%s'\n" "$ICONS"
        [ -z "$FONT" ] || printf "font-name='%s'\n" "$(escape_backslashes "$FONT" | sed "s/'/\\\\'/g")"
    } | write_file "$ROOT/etc/dconf/db/gdm.d/90-chameleon"
    if is_root; then
        dconf update
    fi
    apply_gdm_theme
}

apply_sddm() {
    if [ -n "$SDDM_THEME" ]; then
        theme_folder="$ROOT/usr/share/sddm/themes/$SDDM_THEME"
        config_name="$(ini_get "$theme_folder/metadata.desktop" SddmGreeterTheme ConfigFile || true)"
        config_name="${config_name:-theme.conf}"
        matches "$config_name" "$NAME_PATTERN" || fail "invalid SDDM theme configuration name"
        theme_config="$theme_folder/$config_name.user"
        [ -z "$IMAGE_TARGET" ] || ini_set "$theme_config" General background "$IMAGE_TARGET"
        [ -z "$ICONS" ] || ini_set "$theme_config" General iconTheme "$ICONS"
    fi
    if [ -n "$CURSOR$SDDM_FONT" ]; then
        {
            printf '[Theme]\n'
            [ -z "$CURSOR" ] || printf 'CursorTheme=%s\nCursorSize=%s\n' "$CURSOR" "$CURSOR_SIZE"
            [ -z "$SDDM_FONT" ] || printf 'Font=%s\n' "$SDDM_FONT"
        } | write_file "$ROOT/etc/sddm.conf.d/zz-chameleon.conf"
    fi
    # The legacy sddm.conf has priority over every drop-in.
    if [ -n "$SDDM_FONT" ] && ini_get "$ROOT/etc/sddm.conf" Theme Font >/dev/null; then
        ini_set "$ROOT/etc/sddm.conf" Theme Font "$SDDM_FONT"
    fi
    if [ "$COLORS" = yes ]; then
        colors="$(head -c "$((MAX_COLORS_BYTES + 1))")"
        [ "${#colors}" -le "$MAX_COLORS_BYTES" ] || fail "the SDDM colors are too long"
        if printf '%s\n' "$colors" | grep -Evq '^(\[[A-Za-z:]+(\]\[[A-Za-z]+)?\]|[A-Za-z][A-Za-z0-9-]*=[A-Za-z0-9 ,.#_+-]*|)$'; then
            fail "the SDDM colors are not a KDE color scheme"
        fi
        home="$(greeter_home sddm)"
        {
            printf '%s\n' "$colors"
            [ -z "$SDDM_FONT" ] || printf '\n[General]\nfont=%s\n' "$(escape_backslashes "$SDDM_FONT")"
            [ -z "$ICONS" ] || printf '\n[Icons]\nTheme=%s\n' "$ICONS"
        } | write_user_file sddm "$home/.config/kdeglobals"
        printf '%s\n' "$colors" | write_user_file sddm "$home/.local/share/color-schemes/ChameleonLogin.colors"
    fi
}

apply_lightdm() {
    case "$MANAGER" in
        lightdm-gtk) config="$ROOT/etc/lightdm/lightdm-gtk-greeter.conf" section=greeter ;;
        *) config="$ROOT/etc/lightdm/slick-greeter.conf" section=Greeter ;;
    esac
    [ -z "$IMAGE_TARGET" ] || ini_set "$config" "$section" background "$IMAGE_TARGET"
    if [ -n "$CURSOR" ]; then
        ini_set "$config" "$section" cursor-theme-name "$CURSOR"
        ini_set "$config" "$section" cursor-theme-size "$CURSOR_SIZE"
    fi
    [ -z "$FONT" ] || ini_set "$config" "$section" font-name "$(escape_backslashes "$FONT")"
    [ -z "$ICONS" ] || ini_set "$config" "$section" icon-theme-name "$ICONS"
    case "$SCHEME" in
        dark) ini_set "$config" "$section" theme-name Adwaita-dark ;;
        light) ini_set "$config" "$section" theme-name Adwaita ;;
    esac
    # The greeters are GTK 3 programs, so they read their user's gtk.css: the scheme's colors, then the accent.
    {
        [ -z "$GTK_COLOR_RULES" ] || printf '%s\n' "$GTK_COLOR_RULES"
        gtk3_rules
    } | write_user_file lightdm "$(greeter_home lightdm)/.config/gtk-3.0/gtk.css"
}

apply_regreet() {
    config="$ROOT/etc/greetd/regreet.toml"
    [ -z "$IMAGE_TARGET" ] || ini_set "$config" background path "\"$IMAGE_TARGET\""
    [ -z "$CURSOR" ] || ini_set "$config" GTK cursor_theme_name "\"$CURSOR\""
    [ -z "$FONT" ] || ini_set "$config" GTK font_name "\"$(escape_backslashes "$FONT" | sed 's/"/\\"/g')\""
    [ -z "$ICONS" ] || ini_set "$config" GTK icon_theme_name "\"$ICONS\""
    case "$SCHEME" in
        dark) ini_set "$config" GTK application_prefer_dark_theme true ;;
        light) ini_set "$config" GTK application_prefer_dark_theme false ;;
    esac
    {
        [ -z "$GTK_COLOR_RULES" ] || printf '%s\n' "$GTK_COLOR_RULES"
        gtk4_rules
    } | css_block "$ROOT/etc/greetd/regreet.css"
}

uninstall() {
    rm -f "$ROOT$INSTALLED_HELPER" "$ROOT$POLKIT_RULE"
}

command="${1:-}"
[ $# -eq 0 ] || shift
case "$command" in
    version)
        echo "$HELPER_VERSION"
        exit 0
        ;;
    uninstall)
        uninstall
        exit 0
        ;;
    apply) ;;
    *) fail "usage: chameleon-login-screen version|apply|uninstall" ;;
esac

MANAGER="" ACCENT="" ACCENT_FOREGROUND="" GNOME_ACCENT="" IMAGE="" SDDM_THEME="" CURSOR="" CURSOR_SIZE=24 COLORS=no
GTK_COLORS=no GTK_COLOR_RULES="" SCHEME="" GDM_COLORS=""
ICONS="" FONT="" SDDM_FONT="" COPIES="" FONT_COPIES=""
IMAGE_TARGET=""
while [ $# -gt 0 ]; do
    option="$1"
    case "$option" in
        --sddm-colors)
            COLORS=yes
            shift
            continue
            ;;
        --gtk-colors)
            GTK_COLORS=yes
            shift
            continue
            ;;
    esac
    [ $# -ge 2 ] || fail "$option needs a value"
    value="$2"
    shift 2
    case "$option" in
        --manager) matches "$value" 'gdm|sddm|lightdm-gtk|lightdm-slick|regreet' && MANAGER="$value" ;;
        --accent) matches "$value" "$COLOR_PATTERN" && ACCENT="$value" ;;
        --accent-foreground) matches "$value" "$COLOR_PATTERN" && ACCENT_FOREGROUND="$value" ;;
        --gnome-accent) matches "$value" "$GNOME_ACCENTS" && GNOME_ACCENT="$value" ;;
        --color-scheme) matches "$value" 'light|dark' && SCHEME="$value" ;;
        --gdm-colors) matches "$value" "$COLOR_PATTERN(,$COLOR_PATTERN){5}" && GDM_COLORS="$value" ;;
        --image) matches "$value" '/[^[:cntrl:]]*' && IMAGE="$value" ;;
        --sddm-theme) matches "$value" "$NAME_PATTERN" && SDDM_THEME="$value" ;;
        --cursor-theme) matches "$value" "$NAME_PATTERN" && CURSOR="$value" ;;
        --cursor-size) matches "$value" '[0-9]{1,3}' && [ "$value" -ge 8 ] && [ "$value" -le 256 ] && CURSOR_SIZE="$value" ;;
        --icon-theme) matches "$value" "$NAME_PATTERN" && ICONS="$value" ;;
        --font-name) matches "$value" '[^[:cntrl:]]{1,256}' && FONT="$value" ;;
        --sddm-font) matches "$value" '[^,[:cntrl:]]{1,200},[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?,-1,5,50,0,0,0,0,0' && SDDM_FONT="$value" ;;
        --copy-icon-theme|--copy-cursor-theme) matches "$value" '/[^[:cntrl:]]*' && COPIES="$COPIES$value$NL" ;;
        --copy-font) matches "$value" '/[^[:cntrl:]]*\.[tToO][tT][fFcC]' && FONT_COPIES="$FONT_COPIES$value$NL" ;;
        *) fail "unknown option $option" ;;
    esac || fail "invalid value for $option"
done
[ -n "$MANAGER" ] || fail "--manager is required"
[ "$COLORS" = no ] || [ "$GTK_COLORS" = no ] || fail "--sddm-colors and --gtk-colors both read standard input"
# Read and checked before anything is written; a failure inside a pipeline would go unnoticed.
if [ "$GTK_COLORS" = yes ]; then
    case "$MANAGER" in lightdm-*|regreet) ;; *) fail "--gtk-colors is for LightDM and ReGreet" ;; esac
    GTK_COLOR_RULES="$(read_gtk_colors)"
fi
[ -n "$ACCENT" ] && [ -n "$ACCENT_FOREGROUND" ] && [ -n "$GNOME_ACCENT" ] || fail "--accent, --accent-foreground and --gnome-accent are required"
if [ -n "$SDDM_THEME" ] && [ ! -d "$ROOT/usr/share/sddm/themes/$SDDM_THEME" ]; then
    fail "there is no SDDM theme $SDDM_THEME"
fi
if [ -n "$IMAGE" ] && { [ "$MANAGER" = gdm ] || { [ "$MANAGER" = sddm ] && [ -z "$SDDM_THEME" ]; }; }; then
    fail "this login screen has no background setting"
fi

printf '%s' "$COPIES" | while IFS= read -r folder; do
    copy_icon_theme "$folder"
done
printf '%s' "$FONT_COPIES" | while IFS= read -r font; do
    copy_font "$font"
done
[ -z "$IMAGE" ] || install_image
case "$MANAGER" in
    gdm) apply_gdm ;;
    sddm) apply_sddm ;;
    lightdm-*) apply_lightdm ;;
    regreet) apply_regreet ;;
esac
