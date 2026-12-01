import type {NextConfig} from 'next';
// Embedding and paired-question inference each have a 300s backend budget.
// Leave room for both and database work to return the real JSON result.
const config:NextConfig={experimental:{proxyTimeout:Number(process.env.AI_PROXY_TIMEOUT_MS||660_000)},async rewrites(){return [{source:'/api/:path*',destination:`${process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000'}/api/:path*`}];}};
export default config;
