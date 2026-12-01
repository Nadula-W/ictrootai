import type {NextConfig} from 'next';
// Embedding and instruction inference each have a 120s backend budget. Leave
// room for both and database work so the proxy can return the real JSON result.
const config:NextConfig={experimental:{proxyTimeout:300_000},async rewrites(){return [{source:'/api/:path*',destination:`${process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000'}/api/:path*`}];}};
export default config;
