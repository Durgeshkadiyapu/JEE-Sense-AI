import type { Profile } from "./Student";
import type { Identity } from "./Account";

// Older profile contracts only accept light, dark and system. Mint is a
// browser-local variation of light there. Never send an unsupported enum.
function preferenceKey(user: Identity) {
  return "jee-mint:" + (user.username ? "account:" + user.username : "guest");
}
export function currentTheme(profile?: Profile, user?: Identity) {
  if (
    profile &&
    user &&
    profile.avatar === undefined &&
    profile.theme === "light"
  ) {
    try {
      if (localStorage.getItem(preferenceKey(user)) === "1") return "mint";
    } catch {
      /* Browser storage may be unavailable. */
    }
  }
  return profile?.theme ?? "system";
}
export function rememberMint(user: Identity, theme: string) {
  if (theme === "mint") localStorage.setItem(preferenceKey(user), "1");
  else {
    try {
      localStorage.removeItem(preferenceKey(user));
    } catch {
      /* No local setting to clear. */
    }
  }
}
export function syncLanding() {
  const frame = document.querySelector<HTMLIFrameElement>("iframe.landing");
  const home = frame?.contentDocument?.documentElement;
  if (!home) return;
  const root = document.documentElement;
  home.dataset.theme = root.dataset.theme;
  home.dataset.reduce = root.dataset.reduce;
  home.style.fontSize = root.style.fontSize;
}
