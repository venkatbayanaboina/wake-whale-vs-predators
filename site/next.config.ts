import type { NextConfig } from "next";

// A plain static site: `npm run build` writes it to out/, ready for any host.
const config: NextConfig = {
  output: "export",
  devIndicators: false,
  turbopack: { root: __dirname },
};

export default config;
