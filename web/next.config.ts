import type { NextConfig } from "next";

// 브라우저는 web 하나만 안다. /api/* 요청은 web이 api 컨테이너로 넘긴다.
const apiUrl = process.env.INTERNAL_API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/:path*` }];
  },
};

export default nextConfig;
