#!/bin/sh
# theme-my-gnome-login-screen: applies the user's appearance to the login screen.
#
# Written by Theme My GNOME (https://github.com/augvic/chameleon) for GDM, GNOME's login screen. It runs as root through
# pkexec, and once the user allows it, without a password. So it trusts none of its arguments: every value is checked
# against a strict pattern, it writes only the files named below, it generates their contents itself, and it reads
# the user's own files (icon and cursor themes, and fonts) with that user's permissions.
#
#   theme-my-gnome-login-screen version
#   theme-my-gnome-login-screen apply --manager gdm
#       --accent '#rrggbb' --accent-foreground '#rrggbb' --gnome-accent NAME
#       [--cursor-theme NAME --cursor-size N] [--icon-theme NAME] [--font-name FONT]
#       [--copy-icon-theme FOLDER]... [--copy-font FILE]... [--color-scheme light|dark]
#       [--gdm-colors BACKGROUND,SURFACE,ENTRY,ENTRY-HOVER,TEXT,DIM-TEXT]
#   theme-my-gnome-login-screen uninstall
#
# It takes over from chameleon-login-screen, the same helper under the name of the app Theme My GNOME grew from: its
# files are adopted or removed, so neither its permission nor its changes to the login screen are left behind.
set -eu
umask 022
HELPER_VERSION=1
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
NL='
'
INSTALLED_HELPER=/usr/local/libexec/theme-my-gnome-login-screen
POLKIT_RULE=/etc/polkit-1/rules.d/50-theme-my-gnome-login-screen.rules
LEGACY_HELPER=/usr/local/libexec/chameleon-login-screen
LEGACY_RULE=/etc/polkit-1/rules.d/50-chameleon-login-screen.rules
NAME_PATTERN='[A-Za-z0-9][A-Za-z0-9._+-]{0,127}'
COLOR_PATTERN='#[0-9A-Fa-f]{6}'
GNOME_ACCENTS='blue|teal|green|yellow|orange|red|pink|purple|slate'
MAX_THEME_BYTES=209715200
MAX_FONT_BYTES=67108864

fail() {
    printf 'theme-my-gnome-login-screen: %s\n' "$*" >&2
    exit 1
}

matches() {
    case "$1" in *"$NL"* | "") return 1 ;; esac
    printf '%s\n' "$1" | grep -Eq "^($2)\$"
}

# As root it always works on the real system, for the user pkexec names. Unprivileged it works on a scratch copy of
# a system, for the tests.
if [ "$(id -u)" -eq 0 ]; then
    ROOT=""
    CALLER="${PKEXEC_UID:-}"
    matches "$CALLER" '[0-9]+' || fail "must be started through pkexec"
else
    ROOT="${THEME_MY_GNOME_SYSTEM_ROOT:-}"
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

as_caller() {
    if is_root; then
        setpriv --reuid="$CALLER" --regid="$(passwd_field "$CALLER" 4)" --init-groups -- "$@"
    else
        "$@"
    fi
}

# write_file PATH: replaces a root-owned file with stdin, all at once.
write_file() {
    mkdir -p "$(dirname "$1")"
    temporary="$(mktemp "$1.XXXXXX")"
    cat >"$temporary"
    chmod 644 "$temporary"
    mv -f "$temporary" "$1"
}

escape_backslashes() {
    printf '%s' "$1" | sed 's/\\/\\\\/g'
}

# copy_icon_theme FOLDER: an icon or cursor theme copied where the login screen can read it.
copy_icon_theme() {
    name="$(basename "$1")"
    matches "$name" "$NAME_PATTERN" || fail "invalid icon theme folder: $1"
    icons="$ROOT/usr/share/icons"
    target="$icons/$name"
    # Never replaces a theme the system installed: only an earlier copy made here (or by chameleon-login-screen).
    if [ -e "$target" ] && [ ! -f "$target/.theme-my-gnome-copy" ] && [ ! -f "$target/.chameleon-copy" ]; then
        return 0
    fi
    mkdir -p "$icons"
    work="$(mktemp -d "$icons/.theme-my-gnome.XXXXXX")"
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
    : >"$work/theme/.theme-my-gnome-copy"
    rm -rf "$target"
    mv "$work/theme" "$target"
    rm -rf "$work"
}

# Read and inspect the font as the caller. A content hash confines writes to managed font files.
copy_font() (
    as_caller test -f "$1" || fail "the login screen font is not a regular file"
    folder="$ROOT/usr/local/share/fonts/theme-my-gnome-login"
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
THEME_BACKUP="$THEME_RESOURCE.theme-my-gnome-original"
THEME_STAMP="$ROOT/var/lib/theme-my-gnome/gdm-theme.sha256"
LOGIN_MARKER='/* >>> theme-my-gnome login >>> */'
# chameleon-login-screen's names for the same things.
LEGACY_THEME_BACKUP="$THEME_RESOURCE.chameleon-original"
LEGACY_THEME_STAMP="$ROOT/var/lib/chameleon/gdm-theme.sha256"
LEGACY_LOGIN_MARKER='/* >>> chameleon login >>> */'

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
        -e "s/@INK@/$ink/g" -e "s/@DIM@/$dim/g" -e "s/@SHADE@/$shade/g" <<'THEME_MY_GNOME_LOGIN_CSS'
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
THEME_MY_GNOME_LOGIN_CSS
}

apply_gdm_theme() {
    [ -n "$GDM_COLORS" ] && [ -f "$THEME_RESOURCE" ] || return 0
    if ! command -v glib-compile-resources >/dev/null || ! python3 -c 'from gi.repository import Gio' 2>/dev/null; then
        printf 'theme-my-gnome-login-screen: the login screen keeps its colors: glib-compile-resources or PyGObject is missing\n' >&2
        return 0
    fi
    # The original chameleon-login-screen kept, and its stamp, become this helper's: GNOME Shell's theme as the
    # package installed it, and the one rebuilt last time.
    if [ ! -f "$THEME_BACKUP" ] && [ -f "$LEGACY_THEME_BACKUP" ]; then
        mv -f "$LEGACY_THEME_BACKUP" "$THEME_BACKUP"
    fi
    if [ ! -f "$THEME_STAMP" ] && [ -f "$LEGACY_THEME_STAMP" ]; then
        mkdir -p "$(dirname "$THEME_STAMP")"
        cp -f "$LEGACY_THEME_STAMP" "$THEME_STAMP"
    fi
    current="$(sha256sum "$THEME_RESOURCE" | cut -d' ' -f1)"
    installed="$(cat "$THEME_STAMP" 2>/dev/null || true)"
    # Not the theme written here last time: GNOME Shell's own, from the package. That one becomes the original.
    if [ ! -f "$THEME_BACKUP" ] || [ "$current" != "$installed" ]; then
        cp -f "$THEME_RESOURCE" "$THEME_BACKUP"
    fi
    work="$(mktemp -d)"
    if ! python3 - "$THEME_BACKUP" "$work/theme" <<'THEME_MY_GNOME_EXTRACT'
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
THEME_MY_GNOME_EXTRACT
    then
        rm -rf "$work"
        fail "cannot read GNOME Shell's theme"
    fi
    for variant in dark light; do
        sheet="$work/theme/gnome-shell-$variant.css"
        [ -f "$sheet" ] || continue
        # An original taken while a rebuilt theme was in place already carries the rules: they are replaced.
        awk -v marker="$LOGIN_MARKER" -v legacy="$LEGACY_LOGIN_MARKER" '$0 == marker || $0 == legacy { exit } { print }' "$sheet" >"$sheet.clean"
        { cat "$sheet.clean"; printf '\n%s\n' "$LOGIN_MARKER"; login_css; } >"$sheet"
        rm -f "$sheet.clean"
    done
    if ! glib-compile-resources --sourcedir="$work/theme" --target="$work/theme.gresource" "$work/theme/theme.gresource.xml"; then
        rm -rf "$work"
        fail "cannot rebuild GNOME Shell's theme"
    fi
    chmod 644 "$work/theme.gresource"
    cp -f "$work/theme.gresource" "$THEME_RESOURCE.theme-my-gnome-new"
    mv -f "$THEME_RESOURCE.theme-my-gnome-new" "$THEME_RESOURCE"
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
    } | write_file "$ROOT/etc/dconf/db/gdm.d/90-theme-my-gnome"
    rm -f "$ROOT/etc/dconf/db/gdm.d/90-chameleon"
    if is_root; then
        dconf update
    fi
    apply_gdm_theme
}

uninstall() {
    rm -f "$ROOT$INSTALLED_HELPER" "$ROOT$POLKIT_RULE" "$ROOT$LEGACY_HELPER" "$ROOT$LEGACY_RULE"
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
    *) fail "usage: theme-my-gnome-login-screen version|apply|uninstall" ;;
esac

MANAGER="" ACCENT="" ACCENT_FOREGROUND="" GNOME_ACCENT="" CURSOR="" CURSOR_SIZE=24 SCHEME="" GDM_COLORS=""
ICONS="" FONT="" COPIES="" FONT_COPIES=""
while [ $# -gt 0 ]; do
    option="$1"
    [ $# -ge 2 ] || fail "$option needs a value"
    value="$2"
    shift 2
    case "$option" in
        --manager) matches "$value" 'gdm' && MANAGER="$value" ;;
        --accent) matches "$value" "$COLOR_PATTERN" && ACCENT="$value" ;;
        --accent-foreground) matches "$value" "$COLOR_PATTERN" && ACCENT_FOREGROUND="$value" ;;
        --gnome-accent) matches "$value" "$GNOME_ACCENTS" && GNOME_ACCENT="$value" ;;
        --color-scheme) matches "$value" 'light|dark' && SCHEME="$value" ;;
        --gdm-colors) matches "$value" "$COLOR_PATTERN(,$COLOR_PATTERN){5}" && GDM_COLORS="$value" ;;
        --cursor-theme) matches "$value" "$NAME_PATTERN" && CURSOR="$value" ;;
        --cursor-size) matches "$value" '[0-9]{1,3}' && [ "$value" -ge 8 ] && [ "$value" -le 256 ] && CURSOR_SIZE="$value" ;;
        --icon-theme) matches "$value" "$NAME_PATTERN" && ICONS="$value" ;;
        --font-name) matches "$value" '[^[:cntrl:]]{1,256}' && FONT="$value" ;;
        --copy-icon-theme|--copy-cursor-theme) matches "$value" '/[^[:cntrl:]]*' && COPIES="$COPIES$value$NL" ;;
        --copy-font) matches "$value" '/[^[:cntrl:]]*\.[tToO][tT][fFcC]' && FONT_COPIES="$FONT_COPIES$value$NL" ;;
        *) fail "unknown option $option" ;;
    esac || fail "invalid value for $option"
done
[ -n "$MANAGER" ] || fail "--manager is required"
[ -n "$ACCENT" ] && [ -n "$ACCENT_FOREGROUND" ] && [ -n "$GNOME_ACCENT" ] || fail "--accent, --accent-foreground and --gnome-accent are required"

printf '%s' "$COPIES" | while IFS= read -r folder; do
    copy_icon_theme "$folder"
done
printf '%s' "$FONT_COPIES" | while IFS= read -r font; do
    copy_font "$font"
done
apply_gdm
