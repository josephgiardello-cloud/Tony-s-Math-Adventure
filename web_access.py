"""Accessible local sign-in and recovery pages."""
from __future__ import annotations

from html import escape

from classroom import LocalProfile
from web_views import button, hidden, input_field


def page(title: str, content: str) -> str:
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{escape(title)} - Tony\'s Math Adventure</title>'
            '<link rel="stylesheet" href="/web.css"></head><body>'
            f'<main id="main"><h1>{escape(title)}</h1>{content}</main></body></html>')


def _secret(name: str, label: str, extra: str) -> str:
    return input_field(name, label, kind="password", extra=extra + ' required')


def access(profiles: list[LocalProfile], configured: bool) -> str:
    if not configured:
        return page("Set up classroom access",
            '<p>Set one shared admin password and a six-digit PIN for the existing Default learner. '
            'Other existing profiles must receive a PIN from the teacher before they can be opened.</p>'
            '<p>Passwords of 7 to 128 characters are accepted; a longer, unique password is safer.</p>'
            '<p>The next page shows a one-time recovery code. Save it somewhere safe before continuing. '
            'These controls do not encrypt local files; desktop player selection does not require a PIN.</p>'
            '<form method="post" action="/security">'
            + _secret("password", "Admin password (7 to 128 characters)", 'minlength="7" maxlength="128" autocomplete="new-password"')
            + _secret("confirm", "Confirm admin password", 'minlength="7" maxlength="128" autocomplete="new-password"')
            + _secret("pin", "Default learner PIN (six digits)", 'inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off"')
            + button("Set up access", "setup") + '</form>')
    options = "".join(f'<option value="{escape(p.identifier,quote=True)}">{escape(p.name)}</option>'
                      for p in profiles if not p.error)
    return page("Choose a learner",
        '<p>Choose your learner and enter its six-digit PIN. One learner is active across this server. '
        'Switching closes the previous story and unsubmitted work.</p>'
        '<form method="post" action="/security"><label for="profile">Learner</label>'
        f'<select id="profile" name="profile">{options}</select>'
        + _secret("pin", "Learner PIN", 'inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off"')
        + button("Open learner", "learner_login") + '</form>'
        '<p><a href="/teacher-login">Teacher sign in</a></p>')


def teacher_login() -> str:
    return page("Teacher sign in", '<form method="post" action="/security">'
                + _secret("password", "Teacher password", 'maxlength="128" autocomplete="current-password"')
                + button("Sign in as teacher", "teacher_login") + '</form>'
                '<p><a href="/recover">Forgot teacher password</a></p><p><a href="/access">Choose a learner</a></p>')


def recovery() -> str:
    return page("Recover teacher access",
                '<p>Enter the unused recovery code and choose a new teacher password. '
                'A replacement recovery code will be shown once.</p><form method="post" action="/security">'
                + _secret("code", "Recovery code", 'maxlength="128" autocomplete="off"')
                + _secret("password", "New admin password (7 to 128 characters)", 'minlength="7" maxlength="128" autocomplete="new-password"')
                + _secret("confirm", "Confirm new admin password", 'minlength="7" maxlength="128" autocomplete="new-password"')
                + button("Recover teacher access", "recover") + '</form>'
                '<p><a href="/teacher-login">Back to teacher sign in</a></p>')


def recovery_code(code: str) -> str:
    return page("Save your recovery code",
                '<p>This code is shown only now. Store it somewhere safe and private. '
                'It can be used once to replace the teacher password; recovery then provides a new code. '
                'If this code is lost and the password is forgotten, there is no built-in recovery.</p>'
                f'<p><strong>Recovery code:</strong> <code>{escape(code)}</code></p>'
                '<p><a href="/teacher-login">Continue to teacher sign in</a></p>'
                '<p><a href="/access">Choose a learner</a></p>')


def teacher_controls(context: str, profiles: list[LocalProfile]) -> str:
    out = ('<h2>Manage players</h2><p>Choose an action: <a href="#add-player">Add a player</a>, '
           '<a href="#change-pin">change a PIN</a>, or <a href="#clear-player">clear results</a>.</p>'
           '<p>Admin access expires after 15 minutes. Sign out when finished. '
           'A learner must enter their own PIN; changing the active learner PIN immediately locks that learner. '
           'Replacing the recovery code invalidates the previous code.</p>'
           '<form method="post" action="/security">' + button("Sign out teacher", "teacher_logout") + '</form>'
           '<form method="post" action="/security">' + button("Replace recovery code", "rotate_recovery") + '</form>'
           '<h2 id="add-player">Add a learner</h2><form method="post" action="/security">'
           + hidden("profile_context", context)
           + input_field("name", "Learner nickname", extra='maxlength="40" required')
           + _secret("pin", "New learner PIN (six digits)", 'inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off"')
           + button("Create learner", "profile_create") + '</form>'
           '<h2 id="change-pin">Set or reset a learner PIN</h2><form method="post" action="/security">'
           + hidden("profile_context", context)
           + '<label for="profile">Learner</label><select id="profile" name="profile">'
           + "".join(f'<option value="{escape(p.identifier,quote=True)}">{escape(p.name)}</option>'
                     for p in profiles if not p.error)
           + '</select>'
           + _secret("replacement_pin", "Replacement learner PIN (six digits)", 'inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off"')
           + button("Set learner PIN", "pin_reset") + '</form>'
           '<h2 id="clear-player">Clear learner results</h2>'
           '<p>Clears the selected learner’s stars, rewards, story and Academy results, and adaptive history. '
           'Their profile, PIN and accessibility settings remain. A backup may retain old results. '
           'Close other game windows first; this cannot be undone in the game.</p>'
           '<form method="post" action="/security">' + hidden("profile_context", context)
           + '<label for="clear_profile">Learner to reset</label><select id="clear_profile" name="profile">'
           + "".join(f'<option value="{escape(p.identifier,quote=True)}">{escape(p.name)}</option>'
                     for p in profiles if not p.error)
           + '</select>'
           + input_field("confirm", "Type RESET to confirm", extra='required pattern="RESET" autocomplete="off"')
           + button("Clear results", "clear_results") + '</form>'
           '<p><a href="/access">Choose a learner</a></p>')
    return out
