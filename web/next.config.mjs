/** @type {import('next').NextConfig} */
const API_URL = process.env.WW_API_URL || "http://127.0.0.1:8000";

// WW_STATIC_EXPORT=1 builds plain HTML/JS into web/out, served by the Python API on the same origin
// (used by the Docker image). Otherwise `next dev` proxies /api and /thumbs to the API.
const nextConfig =
  process.env.WW_STATIC_EXPORT === "1"
    ? { output: "export" }
    : {
        async rewrites() {
          return [
            { source: "/api/:path*", destination: `${API_URL}/api/:path*` },
            { source: "/thumbs/:path*", destination: `${API_URL}/thumbs/:path*` },
          ];
        },
      };

export default nextConfig;
