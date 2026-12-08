import type { Metadata } from "next";

import { AppProviders } from "@/components/app-providers";
import { CommandPalette } from "@/components/command-palette";
import { OnboardingWalkthrough } from "@/features/onboarding/components/onboarding-walkthrough";
import "@/styles/globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000"),
  title: "CodeCompass | Codebase Intelligence Studio",
  description:
    "Index repositories, explore code with grounded AI, and review changes in one engineering workspace.",
};

export default function RootLayout({ children }: { children: React.ReactNode }): React.JSX.Element {
  return (
    <html lang="en" suppressHydrationWarning data-scroll-behavior="smooth">
      <body
        suppressHydrationWarning
        className="font-sans antialiased"
      >
        <AppProviders>
          {children}
          <CommandPalette />
          <OnboardingWalkthrough />
        </AppProviders>
      </body>
    </html>
  );
}
