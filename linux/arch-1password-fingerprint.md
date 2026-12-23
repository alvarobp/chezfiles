# Unlock 1Password with a fingerprint on Arch Linux (GNOME)

[1Password system authentication](https://support.1password.com/system-authentication-linux/) uses [polkit](https://wiki.archlinux.org/title/Polkit). GNOME already provides a polkit agent, but Arch’s default polkit PAM configuration doesn’t check fingerprints.

**Security:** This change applies to all polkit prompts. A matching fingerprint can authorize privileged actions without a password. Check the requested action before touching the reader.

1. Run `fprintd-verify` and confirm your [enrolled fingerprint](https://wiki.archlinux.org/title/Fprint) matches.
2. Create a local override only if one doesn’t already exist.

   ```sh
   sudo cp --no-clobber /usr/lib/pam.d/polkit-1 /etc/pam.d/polkit-1
   ```

3. Run `sudoedit /etc/pam.d/polkit-1` and insert this line before the first `auth` entry. Keep the existing entry for password fallback.

   ```text
   auth sufficient pam_fprintd.so max-tries=1 timeout=10
   ```

4. In 1Password, open **Settings → Security** and enable **Unlock using system authentication**.

## Rollback

Disable the 1Password setting and remove the added PAM line. If you created the override solely for this change and made no other edits, delete `/etc/pam.d/polkit-1` to restore Arch’s defaults.
