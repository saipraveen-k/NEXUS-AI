import { existsSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { ALL_NAV_ITEMS, NAVIGATION, getBreadcrumbs, matchNavItem } from "./navigation";

const APP_GROUP_DIR = join(__dirname, "..", "app", "(app)");

describe("navigation registry", () => {
  it("contains the six required sidebar groups in order", () => {
    expect(NAVIGATION.map((g) => g.label)).toEqual([
      "Workspace",
      "Business Intelligence",
      "Knowledge",
      "Governance",
      "Integrations",
      "Administration",
    ]);
  });

  it("has unique ids and hrefs", () => {
    const ids = ALL_NAV_ITEMS.map((i) => i.id);
    const hrefs = ALL_NAV_ITEMS.map((i) => i.href);
    expect(new Set(ids).size).toBe(ids.length);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it.each(ALL_NAV_ITEMS.map((item) => [item.href, item] as const))(
    "%s has a real page file",
    (href) => {
      const segments = href === "/" ? [] : href.slice(1).split("/");
      expect(existsSync(join(APP_GROUP_DIR, ...segments, "page.tsx"))).toBe(true);
    },
  );

  it("documents capabilities and requirements for every planned module", () => {
    for (const item of ALL_NAV_ITEMS.filter((i) => i.availability === "planned")) {
      expect(item.capabilities.length, item.id).toBeGreaterThan(0);
      expect(item.requires.length, item.id).toBeGreaterThan(0);
    }
  });
});

describe("matchNavItem", () => {
  it("matches the root only exactly", () => {
    expect(matchNavItem("/")?.id).toBe("overview");
    expect(matchNavItem("/unknown")).toBeUndefined();
  });

  it("prefers the longest matching prefix", () => {
    expect(matchNavItem("/knowledge")?.id).toBe("knowledge-base");
    expect(matchNavItem("/knowledge/documents")?.id).toBe("documents");
    expect(matchNavItem("/knowledge/documents/123")?.id).toBe("documents");
    expect(matchNavItem("/integrations/marketplace/")?.id).toBe("marketplace");
  });

  it("does not match partial segment names", () => {
    expect(matchNavItem("/tasks-archive")).toBeUndefined();
  });
});

describe("getBreadcrumbs", () => {
  it("returns group and page", () => {
    expect(getBreadcrumbs("/intelligence/sales")).toEqual([
      { label: "Business Intelligence" },
      { label: "Sales Intelligence", href: "/intelligence/sales" },
    ]);
  });

  it("omits the group for pages outside the sidebar", () => {
    expect(getBreadcrumbs("/preferences")).toEqual([
      { label: "Preferences", href: "/preferences" },
    ]);
  });
});
