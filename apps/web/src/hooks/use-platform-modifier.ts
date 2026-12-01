"use client";

import { useSyncExternalStore } from "react";

const noopSubscribe = () => () => {};

function detectMac(): boolean {
  const nav = navigator as Navigator & { userAgentData?: { platform?: string } };
  const platform = nav.userAgentData?.platform ?? navigator.platform ?? "";
  return /mac|iphone|ipad|ipod/i.test(platform);
}

/** "⌘" on Apple platforms, "Ctrl" elsewhere. Renders "Ctrl" on the server. */
export function usePlatformModifier(): "⌘" | "Ctrl" {
  return useSyncExternalStore(
    noopSubscribe,
    () => (detectMac() ? "⌘" : "Ctrl"),
    () => "Ctrl",
  );
}
