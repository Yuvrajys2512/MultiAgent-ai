import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Static export so Tauri can bundle the HUD from `out/` (dev mode still
  // uses the live dev server via tauri.conf.json devUrl).
  output: "export",
};

export default nextConfig;
