#!/usr/bin/env python3
"""
VOICEVOX MCサーバー
テキストを送信してVOICEVOXで音声合成・再生を行うサーバー
"""

import asyncio
import json
import logging
import os
import tempfile
import wave
from pathlib import Path
from typing import Dict, Any

import aiohttp
from aiohttp import web, WSMsgType
import aiofiles
import sys

# ログ設定
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VoicevoxMCServer:
    def __init__(self, voicevox_host: str = "127.0.0.1", voicevox_port: int = 50021):
        self.voicevox_url = f"http://{voicevox_host}:{voicevox_port}"
        self.app = web.Application()
        self.setup_routes()
        self.clients = set()  # WebSocket接続のクライアント管理
        self.temp_dir = Path(tempfile.gettempdir()) / "voicevox_mc"
        self.temp_dir.mkdir(exist_ok=True)

    def setup_routes(self):
        """ルートの設定"""
        self.app.router.add_get('/', self.index)
        self.app.router.add_get('/ws', self.websocket_handler)
        self.app.router.add_post('/speak', self.speak_text)
        self.app.router.add_get('/speakers', self.get_speakers)
        self.app.router.add_get('/health', self.health_check)
        # 静的ファイルルートは run() で設定

    async def index(self, request):
        """メインページ"""
        html = """
<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VOICEVOX MC</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .container { background: #f5f5f5; padding: 20px; border-radius: 8px; }
        textarea { width: 100%; height: 150px; margin: 10px 0; padding: 10px; }
        button { background: #4CAF50; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; margin: 5px; }
        button:hover { background: #45a049; }
        button:disabled { background: #cccccc; cursor: not-allowed; }
        .speaker-select { margin: 10px 0; }
        .status { margin: 10px 0; padding: 10px; border-radius: 4px; }
        .status.success { background: #d4edda; color: #155724; }
        .status.error { background: #f8d7da; color: #721c24; }
        .status.info { background: #d1ecf1; color: #0c5460; }
        .controls { display: flex; gap: 10px; align-items: center; }
    </style>
</head>
<body>
    <div class="container">
        <h1>VOICEVOX MCサーバー</h1>
        
        <div class="speaker-select">
            <label for="speaker">話者:</label>
            <select id="speaker">
                <option value="1">ずんだもん（ノーマル）</option>
                <option value="3">四国めたん（ノーマル）</option>
                <option value="2">四国めたん（あまあま）</option>
                <option value="0">四国めたん（ツンツン）</option>
            </select>
            <button onclick="loadSpeakers()">話者リスト更新</button>
        </div>

        <textarea id="textInput" placeholder="読み上げたいテキストを入力してください...">こんにちは、VOICEVOXです。</textarea>
        
        <div class="controls">
            <button onclick="speakText()" id="speakBtn">読み上げ</button>
            <button onclick="clearText()">クリア</button>
            <button onclick="testConnection()">接続テスト</button>
        </div>

        <div id="status" class="status" style="display: none;"></div>

        <h3>使い方</h3>
        <ul>
            <li>テキストエリアに読み上げたい文章を入力</li>
            <li>話者を選択</li>
            <li>「読み上げ」ボタンをクリック</li>
            <li>音声ファイルが生成され、自動で再生されます</li>
        </ul>

        <h3>APIエンドポイント</h3>
        <ul>
            <li><code>POST /speak</code> - テキスト読み上げ</li>
            <li><code>GET /speakers</code> - 話者一覧取得</li>
            <li><code>GET /health</code> - ヘルスチェック</li>
        </ul>
    </div>

    <script>
        let ws;
        
        function connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${protocol}//${window.location.host}/ws`);
            
            ws.onopen = function() {
                showStatus('WebSocket接続しました', 'success');
            };
            
            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                if (data.type === 'status') {
                    showStatus(data.message, data.status);
                }
            };
            
            ws.onclose = function() {
                showStatus('WebSocket接続が切断されました', 'error');
                setTimeout(connectWebSocket, 3000); // 3秒後に再接続
            };
        }

        async function speakText() {
            const text = document.getElementById('textInput').value;
            const speaker = document.getElementById('speaker').value;
            const btn = document.getElementById('speakBtn');
            
            if (!text.trim()) {
                showStatus('テキストを入力してください', 'error');
                return;
            }

            btn.disabled = true;
            btn.textContent = '処理中...';
            showStatus('音声を生成中...', 'info');

            try {
                const response = await fetch('/speak', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        text: text,
                        speaker: parseInt(speaker)
                    })
                });

                if (response.ok) {
                    const result = await response.json();
                    showStatus('音声生成完了！再生中...', 'success');
                    
                    // 音声ファイルを再生
                    if (result.audio_url) {
                        const audio = new Audio(result.audio_url);
                        audio.play().catch(e => {
                            showStatus('音声の再生に失敗しました: ' + e.message, 'error');
                        });
                    }
                } else {
                    const error = await response.text();
                    showStatus('エラー: ' + error, 'error');
                }
            } catch (error) {
                showStatus('通信エラー: ' + error.message, 'error');
            } finally {
                btn.disabled = false;
                btn.textContent = '読み上げ';
            }
        }

        async function loadSpeakers() {
            try {
                const response = await fetch('/speakers');
                const speakers = await response.json();
                
                const select = document.getElementById('speaker');
                select.innerHTML = '';
                
                speakers.forEach(speaker => {
                    speaker.styles.forEach(style => {
                        const option = document.createElement('option');
                        option.value = style.id;
                        option.textContent = `${speaker.name}（${style.name}）`;
                        select.appendChild(option);
                    });
                });
                
                showStatus('話者リストを更新しました', 'success');
            } catch (error) {
                showStatus('話者リストの取得に失敗: ' + error.message, 'error');
            }
        }

        function clearText() {
            document.getElementById('textInput').value = '';
            showStatus('テキストをクリアしました', 'info');
        }

        async function testConnection() {
            try {
                const response = await fetch('/health');
                const result = await response.json();
                showStatus(`接続OK - ${result.status}`, 'success');
            } catch (error) {
                showStatus('接続テスト失敗: ' + error.message, 'error');
            }
        }

        function showStatus(message, type) {
            const status = document.getElementById('status');
            status.textContent = message;
            status.className = `status ${type}`;
            status.style.display = 'block';
            
            setTimeout(() => {
                status.style.display = 'none';
            }, 5000);
        }

        // ページ読み込み時にWebSocket接続と話者リスト読み込み
        window.onload = function() {
            connectWebSocket();
            loadSpeakers();
        };

        // Enterキーで読み上げ
        document.getElementById('textInput').addEventListener('keydown', function(e) {
            if (e.ctrlKey && e.key === 'Enter') {
                speakText();
            }
        });
    </script>
</body>
</html>
        """
        return web.Response(text=html, content_type='text/html')

    async def websocket_handler(self, request):
        """WebSocket接続ハンドラー"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        
        self.clients.add(ws)
        logger.info(f"WebSocket client connected. Total: {len(self.clients)}")
        
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    if data.get('type') == 'speak':
                        await self.handle_websocket_speak(ws, data)
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f'WebSocket error: {ws.exception()}')
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            self.clients.discard(ws)
            logger.info(f"WebSocket client disconnected. Total: {len(self.clients)}")
        
        return ws

    async def handle_websocket_speak(self, ws, data):
        """WebSocket経由での音声合成リクエスト処理"""
        try:
            text = data.get('text', '')
            speaker = data.get('speaker', 1)
            
            if not text.strip():
                await ws.send_text(json.dumps({
                    'type': 'error',
                    'message': 'テキストが空です'
                }))
                return
            
            # 音声合成実行
            audio_data = await self.synthesize_voice(text, speaker)
            
            if audio_data:
                # 一時ファイルに保存
                audio_path = self.temp_dir / f"audio_{asyncio.current_task().get_name()}.wav"
                async with aiofiles.open(audio_path, 'wb') as f:
                    await f.write(audio_data)
                
                await ws.send_text(json.dumps({
                    'type': 'success',
                    'message': '音声合成完了',
                    'audio_url': f'/static/{audio_path.name}'
                }))
            else:
                await ws.send_text(json.dumps({
                    'type': 'error',
                    'message': '音声合成に失敗しました'
                }))
        
        except Exception as e:
            logger.error(f"WebSocket speak error: {e}")
            await ws.send_text(json.dumps({
                'type': 'error',
                'message': f'エラー: {str(e)}'
            }))

    async def speak_text(self, request):
        """テキスト読み上げAPI"""
        try:
            data = await request.json()
            text = data.get('text', '')
            speaker = data.get('speaker', 1)
            
            if not text.strip():
                return web.json_response(
                    {'error': 'テキストが空です'},
                    status=400
                )
            
            logger.info(f"音声合成リクエスト: speaker={speaker}, text='{text[:50]}...'")
            
            # 音声合成実行
            audio_data = await self.synthesize_voice(text, speaker)
            
            if audio_data:
                # 一時ファイルに保存
                import uuid
                audio_filename = f"audio_{uuid.uuid4().hex}.wav"
                audio_path = self.temp_dir / audio_filename
                
                async with aiofiles.open(audio_path, 'wb') as f:
                    await f.write(audio_data)
                
                # クライアントに通知
                await self.broadcast_to_clients({
                    'type': 'status',
                    'status': 'success',
                    'message': f'音声合成完了: {text[:30]}...'
                })
                
                return web.json_response({
                    'status': 'success',
                    'message': '音声合成完了',
                    'audio_url': f'/audio/{audio_filename}',
                    'text': text,
                    'speaker': speaker
                })
            else:
                return web.json_response(
                    {'error': '音声合成に失敗しました'},
                    status=500
                )
                
        except json.JSONDecodeError:
            return web.json_response(
                {'error': '無効なJSONです'},
                status=400
            )
        except Exception as e:
            logger.error(f"Speak text error: {e}")
            return web.json_response(
                {'error': f'エラー: {str(e)}'},
                status=500
            )

    async def synthesize_voice(self, text: str, speaker: int) -> bytes:
        """VOICEVOX APIを使用して音声合成"""
        try:
            async with aiohttp.ClientSession() as session:
                # 音声クエリの生成
                async with session.post(
                    f"{self.voicevox_url}/audio_query",
                    params={'speaker': speaker, 'text': text}
                ) as response:
                    if response.status != 200:
                        logger.error(f"Audio query failed: {response.status}")
                        return None
                    
                    audio_query = await response.json()
                
                # 音声合成
                async with session.post(
                    f"{self.voicevox_url}/synthesis",
                    params={'speaker': speaker},
                    json=audio_query
                ) as response:
                    if response.status != 200:
                        logger.error(f"Synthesis failed: {response.status}")
                        return None
                    
                    return await response.read()
                    
        except aiohttp.ClientError as e:
            logger.error(f"VOICEVOX connection error: {e}")
            return None
        except Exception as e:
            logger.error(f"Synthesis error: {e}")
            return None

    async def get_speakers(self, request):
        """話者一覧取得API"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.voicevox_url}/speakers") as response:
                    if response.status == 200:
                        speakers = await response.json()
                        return web.json_response(speakers)
                    else:
                        return web.json_response(
                            {'error': 'VOICEVOXサーバーからの話者取得に失敗'},
                            status=500
                        )
        except Exception as e:
            logger.error(f"Get speakers error: {e}")
            return web.json_response(
                {'error': f'エラー: {str(e)}'},
                status=500
            )

    async def health_check(self, request):
        """ヘルスチェックAPI"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.voicevox_url}/speakers") as response:
                    if response.status == 200:
                        return web.json_response({
                            'status': 'OK',
                            'voicevox_status': 'Connected',
                            'server': 'VOICEVOX MC Server'
                        })
                    else:
                        return web.json_response({
                            'status': 'WARNING',
                            'voicevox_status': 'Disconnected',
                            'server': 'VOICEVOX MC Server'
                        }, status=503)
        except Exception as e:
            return web.json_response({
                'status': 'ERROR',
                'voicevox_status': 'Error',
                'error': str(e),
                'server': 'VOICEVOX MC Server'
            }, status=503)

    async def broadcast_to_clients(self, message: Dict[str, Any]):
        """全WebSocketクライアントにメッセージをブロードキャスト"""
        if self.clients:
            message_text = json.dumps(message)
            await asyncio.gather(
                *[client.send_text(message_text) for client in self.clients],
                return_exceptions=True
            )

    def run(self, host: str = '0.0.0.0', port: int = 54321):
        """サーバー起動"""
        logger.info(f"VOICEVOX MCサーバーを起動します: http://{host}:{port}")
        logger.info(f"VOICEVOX API: {self.voicevox_url}")
        
        # 音声ファイル用のディレクトリ設定
        self.app.router.add_static('/audio', self.temp_dir, name='audio')
        
        web.run_app(self.app, host=host, port=port)

def main():
    """メイン関数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='VOICEVOX MCサーバー')
    parser.add_argument('--host', default='0.0.0.0', help='バインドするホスト')
    parser.add_argument('--port', type=int, default=54321, help='バインドするポート')
    parser.add_argument('--voicevox-host', default='127.0.0.1', help='VOICEVOXサーバーのホスト')
    parser.add_argument('--voicevox-port', type=int, default=50021, help='VOICEVOXサーバーのポート')
    
    args = parser.parse_args()
    
    # MCサーバー起動
    server = VoicevoxMCServer(args.voicevox_host, args.voicevox_port)
    server.run(args.host, args.port)

if __name__ == '__main__':
    main()
