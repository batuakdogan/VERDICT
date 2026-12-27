import "@fontsource-variable/newsreader/index.css";
import "@fontsource/ibm-plex-mono/400.css";
import { GeistSans } from "geist/font/sans";
import "./style.css";
export const metadata = {
  title: "VERDICT · Contract review",
  description: "Evidence-backed contract review and evaluation.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={GeistSans.className}>{children}</body>
    </html>
  );
}
