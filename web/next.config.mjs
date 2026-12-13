/** @type {import('next').NextConfig} */
const API_URL = process.env.WW_API_URL || "http://127.0.0.1:8000";

const nextConfig = {
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API_URL}/api/:path*` },
      { source: "/thumbs/:path*", destination: `${API_URL}/thumbs/:path*` },
    ];
  },
};

export default nextConfig;
