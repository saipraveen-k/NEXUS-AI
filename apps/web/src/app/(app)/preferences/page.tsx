import type { Metadata } from "next";

import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { SignedInDevices } from "@/components/auth/signed-in-devices";
import { TwoFactorSettings } from "@/components/auth/two-factor-settings";
import { PageHeader } from "@/components/modules/page-header";
import { ThemeSelector } from "@/components/modules/theme-selector";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Kbd } from "@/components/ui/kbd";

export const metadata: Metadata = { title: "Preferences" };

const SHORTCUTS = [
  { keys: ["Ctrl", "K"], label: "Open command palette" },
  { keys: ["Ctrl", "B"], label: "Collapse or expand the sidebar" },
  { keys: ["Esc"], label: "Close dialogs and menus" },
];

export default function PreferencesPage() {
  return (
    <>
      <PageHeader
        title="Preferences"
        description="Personal interface settings. These are stored in this browser and apply only to you."
      />
      <div className="grid max-w-3xl gap-4">
        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Appearance</CardTitle>
            <CardDescription>
              Dark is the default. System follows your operating system.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ThemeSelector />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Password</CardTitle>
            <CardDescription>
              Changing it signs out every other device. You&apos;ll get an email about the change.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ChangePasswordForm />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Two-factor sign-in</CardTitle>
            <CardDescription>
              A code from your phone as well as your password, so a leaked password isn&apos;t
              enough.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <TwoFactorSettings />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Signed-in devices</CardTitle>
            <CardDescription>
              Sign out anything you don&apos;t recognise, then change your password.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <SignedInDevices />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Keyboard shortcuts</CardTitle>
            <CardDescription>Use ⌘ instead of Ctrl on macOS.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="divide-y divide-border">
              {SHORTCUTS.map((shortcut) => (
                <li
                  key={shortcut.label}
                  className="flex items-center justify-between py-2.5 text-[13px] text-fg-secondary"
                >
                  {shortcut.label}
                  <span className="flex gap-1">
                    {shortcut.keys.map((key) => (
                      <Kbd key={key}>{key}</Kbd>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
