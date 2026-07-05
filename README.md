# YouTube Download API

A simple API to get YouTube video information and download links. Deployable on Vercel.

## Features

- Get video information (title, thumbnail, duration, etc.)
- Get available quality options (1080p, 720p, etc.)
- Get direct download URLs
- Fallback to popular download services (Y2Mate, SaveFrom.net, etc.)
- Support for video and audio (MP3) formats
- CORS enabled for cross-origin requests

## Deployment

### Deploy to Vercel

1. Fork this repository
2. Go to [Vercel](https://vercel.com)
3. Click "Add New" → "Project"
4. Import your repository
5. Click "Deploy"

### Deploy using CLI

```bash
npm i -g vercel
vercel