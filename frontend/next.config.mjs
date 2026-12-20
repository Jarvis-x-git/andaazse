// Production is one origin. During development Next proxies the same paths to Uvicorn.
export default {
  ...(process.env.NODE_ENV === 'development' ? {
    experimental: {proxyClientMaxBodySize: '102mb'},
    async rewrites() {
      return [{source: '/api/:path*', destination: 'http://127.0.0.1:8000/api/:path*'}]
    },
  } : {output:'export'}),
  images: {unoptimized:true},
  devIndicators:false,
}
