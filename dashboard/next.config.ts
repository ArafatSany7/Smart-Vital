import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  env: {
    NEXT_PUBLIC_SMARTVITALS_MODE: process.env.SMARTVITALS_API_URL ? "api" : "local",
  },
  agentRules: false,
  devIndicators: {
    position: "bottom-left",
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
