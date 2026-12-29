import "@fontsource-variable/schibsted-grotesk/wght.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "Wake market simulator",
  description: "A 3D replay of a simulated market: a whale trades a huge block of shares while predators read the public tape and try to catch it.",
};
export const viewport: Viewport = { themeColor: "#0d6573", colorScheme: "light" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
