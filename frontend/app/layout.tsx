import type { Metadata } from "next";
import "./styles.css";
export const metadata: Metadata = {
  title: "Andaaz Se · A family cookbook",
  description:
    "Keep the words, gestures and small details behind family recipes.",
  icons: { icon: "/pot.svg" },
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
