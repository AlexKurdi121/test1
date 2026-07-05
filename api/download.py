# api/download.py
import json
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler
from yt_dlp import YoutubeDL

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Parse query parameters
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        
        # Get parameters
        video_url = params.get('url', [None])[0]
        quality = params.get('quality', ['1080p'])[0]
        format_type = params.get('format', ['mp4'])[0]
        
        # Handle CORS preflight
        if self.path == '/favicon.ico':
            self.send_response(404)
            self.end_headers()
            return
        
        # Validate URL
        if not video_url:
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({
                'error': 'Missing video URL parameter',
                'usage': '?url=https://www.youtube.com/watch?v=VIDEO_ID&quality=1080p&format=mp4'
            }).encode())
            return
        
        # Extract video ID
        video_id = self.extract_video_id(video_url)
        if not video_id:
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({
                'error': 'Invalid YouTube URL',
                'supported': ['youtube.com/watch?v=', 'youtu.be/', 'youtube.com/embed/']
            }).encode())
            return
        
        try:
            # Get video info
            result = self.get_video_info(video_url, video_id, quality, format_type)
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
            self.end_headers()
            self.wfile.write(json.dumps(result, indent=2).encode())
            
        except Exception as e:
            error_msg = str(e)
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({
                'error': 'Failed to process video',
                'details': error_msg
            }).encode())
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def extract_video_id(self, url):
        """Extract YouTube video ID from various URL formats"""
        patterns = [
            r'(?:youtube\.com\/watch\?v=)([\w-]+)',
            r'(?:youtu\.be\/)([\w-]+)',
            r'(?:youtube\.com\/embed\/)([\w-]+)',
            r'(?:youtube\.com\/v\/)([\w-]+)'
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    def get_video_info(self, url, video_id, quality, format_type):
        """Get video information and download options"""
        
        # Configure yt-dlp
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'skip_download': True,
            'format': 'bestaudio/best' if format_type == 'mp3' else 'best',
            'format_sort': ['res:' + quality.replace('p', '')] if quality != 'audio' else None,
        }
        
        # Remove None values
        ydl_opts = {k: v for k, v in ydl_opts.items() if v is not None}
        
        with YoutubeDL(ydl_opts) as ydl:
            # Extract video info
            info = ydl.extract_info(url, download=False)
            
            # Get formats
            formats = []
            if 'formats' in info:
                for f in info['formats']:
                    if f.get('height') or f.get('acodec') != 'none':
                        formats.append({
                            'quality': f'{f.get("height", 0)}p' if f.get('height') else 'audio',
                            'format': f.get('ext', 'mp4'),
                            'filesize': f.get('filesize', 0),
                            'filesize_mb': round(f.get('filesize', 0) / 1024 / 1024, 2) if f.get('filesize') else 0,
                            'url': f.get('url', ''),
                            'acodec': f.get('acodec', ''),
                            'vcodec': f.get('vcodec', ''),
                            'fps': f.get('fps', 0)
                        })
            
            # Get best download URL for selected quality
            download_url = None
            best_format = None
            
            for f in formats:
                if f['quality'] == quality or (quality == 'audio' and f['quality'] == 'audio'):
                    if not download_url or f.get('filesize', 0) > best_format.get('filesize', 0):
                        download_url = f['url']
                        best_format = f
                        break
            
            # If no specific quality found, use the best one
            if not download_url and formats:
                best_format = formats[0]
                download_url = formats[0]['url']
            
            # Get quality options
            quality_options = self.get_quality_options(formats)
            
            # Prepare response
            response = {
                'success': True,
                'videoId': video_id,
                'title': info.get('title', 'Unknown Title'),
                'thumbnail': info.get('thumbnail', f'https://img.youtube.com/vi/{video_id}/maxresdefault.jpg'),
                'duration': info.get('duration', 0),
                'duration_formatted': self.format_duration(info.get('duration', 0)),
                'author': info.get('uploader', 'Unknown Author'),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'downloadUrl': download_url,
                'selectedQuality': quality,
                'selectedFormat': format_type,
                'formats': formats[:10],  # Limit to 10 formats
                'qualityOptions': quality_options,
                'downloadServices': self.get_download_services(video_id),
                'apiInfo': {
                    'version': '1.0.0',
                    'endpoint': '/api/download',
                    'parameters': {
                        'url': 'YouTube video URL (required)',
                        'quality': f'Quality option (default: 1080p, options: {", ".join(quality_options[:5])})',
                        'format': 'Format (mp4 or mp3, default: mp4)'
                    }
                }
            }
            
            return response
    
    def get_quality_options(self, formats):
        """Extract unique quality options from formats"""
        qualities = set()
        for f in formats:
            if f.get('height'):
                height = f['height']
                if height >= 2160:
                    qualities.add('2160p')
                elif height >= 1440:
                    qualities.add('1440p')
                elif height >= 1080:
                    qualities.add('1080p')
                elif height >= 720:
                    qualities.add('720p')
                elif height >= 480:
                    qualities.add('480p')
                elif height >= 360:
                    qualities.add('360p')
                else:
                    qualities.add(f'{height}p')
            elif f.get('acodec') != 'none' and f.get('vcodec') == 'none':
                qualities.add('audio')
        
        # Sort qualities (highest first)
        sorted_qualities = sorted(
            [q for q in qualities if q != 'audio'],
            key=lambda x: int(x.replace('p', '')),
            reverse=True
        )
        
        # Add audio at the end
        if 'audio' in qualities:
            sorted_qualities.append('audio')
        
        return sorted_qualities
    
    def get_download_services(self, video_id):
        """Get alternative download service links (always work)"""
        return [
            {
                'name': 'Y2Mate',
                'url': f'https://www.y2mate.com/youtube/{video_id}',
                'description': 'Popular download service with multiple quality options'
            },
            {
                'name': 'SaveFrom.net',
                'url': f'https://en.savefrom.net/#url=https://www.youtube.com/watch?v={video_id}',
                'description': 'Fast and reliable download service'
            },
            {
                'name': 'SnapSave',
                'url': f'https://snapsave.app/?url=https://www.youtube.com/watch?v={video_id}',
                'description': 'Supports both video and audio downloads'
            },
            {
                'name': 'YT5s',
                'url': f'https://yt5s.com/en?url=https://www.youtube.com/watch?v={video_id}',
                'description': 'Alternative download service'
            }
        ]
    
    def format_duration(self, seconds):
        """Format duration in seconds to HH:MM:SS"""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        
        if hours > 0:
            return f'{hours:02d}:{minutes:02d}:{seconds:02d}'
        else:
            return f'{minutes:02d}:{seconds:02d}'

# For local testing
if __name__ == '__main__':
    from http.server import HTTPServer
    server = HTTPServer(('localhost', 8000), handler)
    print('🚀 YouTube Download API running on http://localhost:8000')
    print('📊 Endpoint: http://localhost:8000/api/download?url=YOUR_VIDEO_URL')
    print('\nExample:')
    print('  http://localhost:8000/api/download?url=https://www.youtube.com/watch?v=dQw4w9WgXcQ')
    print('  http://localhost:8000/api/download?url=https://www.youtube.com/watch?v=dQw4w9WgXcQ&quality=720p')
    print('  http://localhost:8000/api/download?url=https://youtu.be/dQw4w9WgXcQ&format=mp3')
    print('\nPress Ctrl+C to stop')
    server.serve_forever()