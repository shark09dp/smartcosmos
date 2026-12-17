import type { Metadata, Viewport } from "next";
import "./globals.css";
import { UiProviders } from "@/src/components/ui";
import { AppearanceProvider, themeBootScript } from "@/src/providers/AppearanceProvider";
import { SessionProvider } from "@/src/providers/SessionProvider";

export const metadata: Metadata = {
  title: "SmartCosmos",
  description: "Astrofotografia para iniciantes: planeje, fotografe, empilhe e aprenda.",
};

export const viewport: Viewport = {
  themeColor: "#0b0e14",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" data-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootScript }} />
      </head>
      <body className="min-h-screen antialiased">
        <AppearanceProvider>
          <SessionProvider>
            <UiProviders>{children}</UiProviders>
          </SessionProvider>
        </AppearanceProvider>
      </body>
    </html>
  );
}
