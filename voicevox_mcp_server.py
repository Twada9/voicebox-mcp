#!/usr/bin/env python3
"""
VOICEVOX MCP Server
VOICEVOXエンジンと連携する音声合成MCPサーバー
"""

import asyncio
import logging
import json
import sys
import os
import tempfile
import subprocess
import platform
import re
from datetime import datetime
from typing import Any, Dict, List
import aiohttp

# MCP imports
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
import mcp.types as types

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stderr)  # MCPクライアントがstderrを読み取り
    ]
)
logger = logging.getLogger("voicevox-mcp")

# VOICEVOX設定
VOICEVOX_API_BASE = "http://127.0.0.1:50021"

# 音声ファイル保存ディレクトリ
AUDIO_DIR = os.path.expanduser("~/voicevox_audio")
os.makedirs(AUDIO_DIR, exist_ok=True)

# 英語→カタカナ変換辞書
# ユーザー提供の辞書を統合し、キーを小文字に正規化
RAW_ENGLISH_TO_KATAKANA = {
    # プログラミング関連
    "SwiftUI": "スイフトUI", "NavigationStack": "ナビゲーションスタック", "navigationDestination": "ナビゲーションデスティネーション",
    "API": "エーピーアイ", "iOS": "アイオーエス", "macOS": "マックオーエス", "Xcode": "エックスコード", "Apple": "アップル",
    "iPhone": "アイフォン", "iPad": "アイパッド", "App": "アプリ", "application": "アプリケーション", "Swift": "スイフト",
    "JavaScript": "ジャバスクリプト", "Python": "パイソン", "React": "リアクト", "Vue": "ビュー", "Angular": "アンギュラー",
    "HTML": "エイチティーエムエル", "CSS": "シーエスエス", "JSON": "ジェイソン", "XML": "エックスエムエル", "URL": "ユーアールエル",
    "HTTP": "エイチティーティーピー", "HTTPS": "エイチティーティーピーエス", "REST": "レスト", "GraphQL": "グラフキューエル",
    "SQL": "エスキューエル", "NoSQL": "ノーエスキューエル", "MongoDB": "モンゴデービー", "MySQL": "マイエスキューエル",
    "PostgreSQL": "ポストグレエスキューエル", "Redis": "レディス", "AWS": "エーダブリューエス", "Azure": "アジュール",
    "Google": "グーグル", "Firebase": "ファイアベース", "Docker": "ドッカー", "Kubernetes": "クバネティス",
    "GitHub": "ギットハブ", "GitLab": "ギットラブ", "Git": "ギット", "npm": "エヌピーエム", "Node.js": "ノードジェイエス",
    "TypeScript": "タイプスクリプト", "framework": "フレームワーク", "library": "ライブラリ", "module": "モジュール",
    "component": "コンポーネント", "function": "ファンクション", "method": "メソッド", "class": "クラス", "object": "オブジェクト",
    "variable": "バリアブル", "array": "アレイ", "string": "ストリング", "number": "ナンバー", "boolean": "ブーリアン",
    "true": "トゥルー", "false": "ファルス", "null": "ヌル", "undefined": "アンディファインド", "error": "エラー", "bug": "バグ",
    "test": "テスト", "debug": "デバッグ", "build": "ビルド", "compile": "コンパイル", "deploy": "デプロイ",
    "release": "リリース", "version": "バージョン", "update": "アップデート", "upgrade": "アップグレード", "install": "インストール",
    "download": "ダウンロード", "upload": "アップロード", "backup": "バックアップ", "restore": "リストア", "save": "セーブ",
    "load": "ロード", "open": "オープン", "close": "クローズ", "start": "スタート", "stop": "ストップ", "run": "ラン",
    "execute": "エクセキュート", "delete": "デリート", "remove": "リムーブ", "add": "アッド", "create": "クリエート",
    "make": "メイク", "get": "ゲット", "set": "セット", "put": "プット", "post": "ポスト", "send": "センド",
    "receive": "レシーブ", "read": "リード", "write": "ライト", "copy": "コピー", "paste": "ペースト", "cut": "カット",
    "move": "ムーブ", "click": "クリック", "tap": "タップ", "swipe": "スワイプ", "scroll": "スクロール", "zoom": "ズーム",
    "search": "サーチ", "find": "ファインド", "filter": "フィルター", "sort": "ソート", "edit": "エディット",
    "modify": "モディファイ", "change": "チェンジ", "replace": "リプレース", "insert": "インサート", "select": "セレクト",
    "choose": "チューズ", "pick": "ピック", "option": "オプション", "setting": "セッティング", "config": "コンフィグ",
    "configuration": "コンフィギュレーション", "preference": "プリファレンス", "default": "デフォルト", "custom": "カスタム",
    "theme": "テーマ", "style": "スタイル", "design": "デザイン", "layout": "レイアウト", "format": "フォーマット",
    "template": "テンプレート", "sample": "サンプル", "example": "エグザンプル", "demo": "デモ", "tutorial": "チュートリアル",
    "guide": "ガイド", "help": "ヘルプ", "support": "サポート", "documentation": "ドキュメンテーション", "manual": "マニュアル",
    "link": "リンク", "path": "パス", "route": "ルート", "navigation": "ナビゲーション",
    "menu": "メニュー", "button": "ボタン", "icon": "アイコン", "image": "イメージ", "logo": "ロゴ", "title": "タイトル",
    "header": "ヘッダー", "footer": "フッター", "sidebar": "サイドバー", "content": "コンテント", "body": "ボディ",
    "section": "セクション", "chapter": "チャプター", "paragraph": "パラグラフ", "line": "ライン", "word": "ワード",
    "character": "キャラクター", "letter": "レター", "space": "スペース", "tab": "タブ", "margin": "マージン",
    "padding": "パディング", "border": "ボーダー", "color": "カラー", "background": "バックグラウンド",
    "foreground": "フォアグラウンド", "font": "フォント", "size": "サイズ", "width": "ウィズ", "height": "ハイト",
    "length": "レングス", "position": "ポジション", "location": "ロケーション", "place": "プレース", "area": "エリア",
    "region": "リージョン", "zone": "ゾーン", "level": "レベル", "grade": "グレード", "rank": "ランク", "order": "オーダー",
    "list": "リスト", "item": "アイテム", "element": "エレメント", "part": "パート", "piece": "ピース", "unit": "ユニット",
    "block": "ブロック", "chunk": "チャンク", "fragment": "フラグメント", "token": "トークン",
    "key": "キー", "value": "バリュー", "pair": "ペア", "match": "マッチ", "result": "リザルト", "output": "アウトプット",
    "input": "インプット", "request": "リクエスト", "response": "レスポンス", "status": "ステータス", "state": "ステート",
    "mode": "モード", "type": "タイプ", "kind": "カインド", "form": "フォーム", "shape": "シェイプ", "structure": "ストラクチャ",
    "pattern": "パターン", "model": "モデル", "package": "パッケージ", "bundle": "バンドル", "archive": "アーカイブ",
    "collection": "コレクション", "group": "グループ", "category": "カテゴリー", "tag": "タグ", "label": "ラベル",
    "name": "ネーム", "id": "アイディー", "identifier": "アイデンティファイアー", "code": "コード", "password": "パスワード",
    "session": "セッション", "cookie": "クッキー", "cache": "キャッシュ", "memory": "メモリー", "storage": "ストレージ",
    "disk": "ディスク", "drive": "ドライブ", "cloud": "クラウド", "online": "オンライン", "offline": "オフライン",
    "local": "ローカル", "remote": "リモート", "global": "グローバル", "public": "パブリック", "private": "プライベート",
    "secure": "セキュア", "safe": "セーフ", "dangerous": "デンジャラス", "risk": "リスク", "warning": "ワーニング",
    "alert": "アラート", "notification": "ノーティフィケーション", "popup": "ポップアップ", "modal": "モーダル",
    "dialog": "ダイアログ", "window": "ウィンドウ", "panel": "パネル", "view": "ビュー", "screen": "スクリーン",
    "display": "ディスプレイ", "monitor": "モニター", "camera": "カメラ", "microphone": "マイクロフォン", "speaker": "スピーカー",
    "headphone": "ヘッドフォン", "keyboard": "キーボード", "mouse": "マウス", "trackpad": "トラックパッド",
    "touch": "タッチ", "gesture": "ジェスチャー", "pinch": "ピンチ", "rotate": "ローテート", "shake": "シェイク",
    "tilt": "ティルト", "accelerometer": "アクセロメーター", "gyroscope": "ジャイロスコープ", "gps": "ジーピーエス",
    "bluetooth": "ブルートゥース", "wifi": "ワイファイ", "cellular": "セルラー", "internet": "インターネット",
    "connection": "コネクション", "signal": "シグナル", "band": "バンド", "frequency": "フリクエンシー", "channel": "チャンネル",
    "stream": "ストリーム", "flow": "フロー", "pipe": "パイプ", "queue": "キュー", "stack": "スタック", "heap": "ヒープ",
    "tree": "ツリー", "graph": "グラフ", "chart": "チャート", "table": "テーブル", "row": "ロー", "column": "コラム",
    "cell": "セル", "field": "フィールド", "record": "レコード", "entry": "エントリー", "log": "ログ", "history": "ヒストリー",
    "timeline": "タイムライン", "calendar": "カレンダー", "schedule": "スケジュール", "agenda": "アジェンダ", "event": "イベント",
    "task": "タスク", "job": "ジョブ", "process": "プロセス", "thread": "スレッド", "worker": "ワーカー", "service": "サービス",
    "daemon": "デーモン", "agent": "エージェント", "bot": "ボット", "robot": "ロボット", "machine": "マシン",
    "engine": "エンジン", "driver": "ドライバー", "plugin": "プラグイン", "extension": "エクステンション", "addon": "アドオン",
    "widget": "ウィジェット", "tool": "ツール", "utility": "ユーティリティ", "helper": "ヘルパー", "assistant": "アシスタント",
    "manager": "マネージャー", "controller": "コントローラー", "handler": "ハンドラー", "processor": "プロセッサー",
    "parser": "パーサー", "scanner": "スキャナー", "reader": "リーダー", "writer": "ライター", "editor": "エディター",
    "viewer": "ビューアー", "browser": "ブラウザー", "explorer": "エクスプローラー", "finder": "ファインダー",
    "index": "インデックス", "crawler": "クローラー", "spider": "スパイダー", "scraper": "スクレイパー",
    "extractor": "エクストラクター", "converter": "コンバーター", "transformer": "トランスフォーマー",
    "translator": "トランスレーター", "encoder": "エンコーダー", "decoder": "デコーダー", "compressor": "コンプレッサー",
    "decompressor": "デコンプレッサー", "validator": "バリデーター", "checker": "チェッカー", "tracker": "トラッカー",
    "logger": "ロガー", "recorder": "レコーダー", "player": "プレイヤー", "streamer": "ストリーマー",
    "broadcaster": "ブロードキャスター", "publisher": "パブリッシャー", "subscriber": "サブスクライバー",
    "listener": "リスナー", "observer": "オブザーバー", "watcher": "ウォッチャー", "guard": "ガード",
    "interceptor": "インターセプター", "middleware": "ミドルウェア", "gateway": "ゲートウェイ",
    "router": "ルーター", "switch": "スイッチ", "hub": "ハブ", "bridge": "ブリッジ", "adapter": "アダプター",
    "wrapper": "ラッパー", "container": "コンテナー", "box": "ボックス", "zip": "ジップ", "tar": "ター", "gz": "ジーゼット",
    "exe": "エグゼ", "dll": "ディーエルエル", "so": "エスオー", "jar": "ジャー", "war": "ワー", "ear": "イアー",
    "deb": "デブ", "rpm": "アールピーエム", "msi": "エムエスアイ", "dmg": "ディーエムジー", "iso": "アイエスオー",
    "img": "アイエムジー", "bin": "ビン", "hex": "ヘックス", "oct": "オクト", "dec": "デック", "base64": "ベース６４",
    "utf8": "ユーティーエフ８", "ascii": "アスキー", "unicode": "ユニコード", "regex": "レジェックス",
    "regexp": "レジェックスピー", "glob": "グロブ", "wildcard": "ワイルドカード", "placeholder": "プレースホルダー",
    "mock": "モック", "stub": "スタブ", "fake": "フェイク", "dummy": "ダミー", "trial": "トライアル", "beta": "ベータ",
    "alpha": "アルファ", "gamma": "ガンマ", "delta": "デルタ", "epsilon": "エプシロン", "theta": "シータ", "lambda": "ラムダ",
    "sigma": "シグマ", "omega": "オメガ", "pi": "パイ", "phi": "ファイ", "psi": "プサイ", "chi": "カイ", "rho": "ロー",
    "tau": "タウ", "mu": "ミュー", "nu": "ニュー", "xi": "グザイ", "zeta": "ゼータ", "eta": "イータ", "iota": "イオタ",
    "kappa": "カッパ", "omicron": "オミクロン", "upsilon": "ウプシロン", "matrix": "マトリックス", "vector": "ベクター",
    "scalar": "スカラー", "tensor": "テンソル", "dimension": "ディメンション", "coordinate": "コーディネート",
    "axis": "アクシス", "origin": "オリジン", "point": "ポイント", "curve": "カーブ", "surface": "サーフェス",
    "plane": "プレーン", "sphere": "スフィア", "circle": "サークル", "square": "スクエア", "rectangle": "レクタングル",
    "triangle": "トライアングル", "polygon": "ポリゴン", "mesh": "メッシュ", "geometry": "ジオメトリ", "topology": "トポロジー",
    "algorithm": "アルゴリズム", "heuristic": "ヒューリスティック", "optimization": "オプティマイゼーション",
    "performance": "パフォーマンス", "efficiency": "エフィシエンシー", "complexity": "コンプレキシティ",
    "scalability": "スケーラビリティ", "reliability": "リライアビリティ", "availability": "アベイラビリティ",
    "durability": "デュラビリティ", "consistency": "コンシステンシー", "integrity": "インテグリティ", "security": "セキュリティ",
    "privacy": "プライバシー", "anonymity": "アノニミティ", "authentication": "オーセンティケーション",
    "authorization": "オーソライゼーション", "encryption": "エンクリプション", "decryption": "デクリプション", "hash": "ハッシュ",
    "checksum": "チェックサム", "signature": "シグネチャ", "certificate": "サーティフィケート", "license": "ライセンス",
    "copyright": "コピーライト", "patent": "パテント", "trademark": "トレードマーク", "brand": "ブランド", "avatar": "アバター",
    "profile": "プロファイル", "account": "アカウント", "username": "ユーザーネーム", "email": "イーメール", "address": "アドレス",
    "phone": "フォン", "contact": "コンタクト", "friend": "フレンド", "follower": "フォロワー", "following": "フォローイング",
    "subscription": "サブスクリプション", "membership": "メンバーシップ", "premium": "プレミアム", "pro": "プロ",
    "basic": "ベーシック", "standard": "スタンダード", "advanced": "アドバンスド", "enterprise": "エンタープライズ",
    "business": "ビジネス", "personal": "パーソナル", "individual": "インディビジュアル", "corporate": "コーポレート",
    "commercial": "コマーシャル", "nonprofit": "ノンプロフィット", "academic": "アカデミック", "educational": "エデュケーショナル",
    "research": "リサーチ", "development": "デベロップメント", "production": "プロダクション", "staging": "ステージング",
    "testing": "テスティング", "debugging": "デバッギング", "profiling": "プロファイリング", "monitoring": "モニタリング",
    "logging": "ロギング", "tracking": "トラッキング", "analytics": "アナリティクス", "metrics": "メトリクス",
    "statistics": "スタティスティクス", "report": "レポート", "dashboard": "ダッシュボード", "visualization": "ビジュアライゼーション",
    "diagram": "ダイアグラム", "flowchart": "フローチャート", "roadmap": "ロードマップ", "milestone": "マイルストーン",
    "goal": "ゴール", "objective": "オブジェクティブ", "target": "ターゲット", "requirement": "リクワイアメント",
    "specification": "スペシフィケーション", "architecture": "アーキテクチャ", "principle": "プリンシプル",
    "practice": "プラクティス", "methodology": "メソドロジー", "approach": "アプローチ", "strategy": "ストラテジー",
    "tactic": "タクティック", "technique": "テクニック", "skill": "スキル", "expertise": "エクスパティーズ",
    "knowledge": "ナレッジ", "experience": "エクスペリエンス", "context": "コンテキスト", "scenario": "シナリオ",
    "use case": "ユースケース", "workflow": "ワークフロー", "pipeline": "パイプライン", "procedure": "プロシージャ",
    "protocol": "プロトコル", "convention": "コンベンション", "guideline": "ガイドライン", "rule": "ルール",
    "policy": "ポリシー", "regulation": "レギュレーション", "compliance": "コンプライアンス", "audit": "オーディット",
    "review": "レビュー", "inspection": "インスペクション", "validation": "バリデーション", "verification": "ベリフィケーション",
    "confirmation": "コンファメーション", "approval": "アプルーバル", "acceptance": "アクセプタンス",
    "rejection": "リジェクション", "feedback": "フィードバック", "comment": "コメント", "suggestion": "サジェスチョン",
    "recommendation": "レコメンデーション", "advice": "アドバイス", "tip": "ティップ", "hint": "ヒント", "clue": "クルー",
    "solution": "ソリューション", "answer": "アンサー", "question": "クエスチョン", "problem": "プロブレム",
    "issue": "イシュー", "challenge": "チャレンジ", "difficulty": "ディフィカルティ", "obstacle": "オブスタクル",
    "barrier": "バリア", "limitation": "リミテーション", "constraint": "コンストレイント",
    "restriction": "リストリクション", "boundary": "バウンダリー", "scope": "スコープ", "range": "レンジ",
    "domain": "ドメイン", "sector": "セクター", "industry": "インダストリー", "market": "マーケット",
    "economy": "エコノミー", "finance": "ファイナンス", "budget": "バジェット", "cost": "コスト", "price": "プライス",
    "worth": "ワース", "benefit": "ベネフィット", "advantage": "アドバンテージ", "disadvantage": "ディスアドバンテージ",
    "opportunity": "オポチュニティ", "chance": "チャンス", "possibility": "ポッシビリティ", "probability": "プロバビリティ",
    "likelihood": "ライクリフッド", "certainty": "サーテンティ", "uncertainty": "アンサーテンティ",
    "ambiguity": "アンビギュイティ", "clarity": "クラリティ", "transparency": "トランスパレンシー",
    "visibility": "ビジビリティ", "accessibility": "アクセシビリティ", "usability": "ユーザビリティ",
    "readability": "リーダビリティ", "maintainability": "メンテナビリティ", "extensibility": "エクステンシビリティ",
    "flexibility": "フレキシビリティ", "adaptability": "アダプタビリティ", "portability": "ポータビリティ",
    "compatibility": "コンパチビリティ", "interoperability": "インターオペラビリティ", "integration": "インテグレーション",
    "migration": "マイグレーション", "downgrade": "ダウングレード", "rollback": "ロールバック", "recovery": "リカバリー",
    "sync": "シンク", "synchronization": "シンクロナイゼーション", "replication": "レプリケーション",
    "distribution": "ディストリビューション", "deployment": "デプロイメント", "installation": "インストレーション",
    "setup": "セットアップ", "initialization": "イニシャライゼーション", "bootstrap": "ブートストラップ",
    "startup": "スタートアップ", "shutdown": "シャットダウン", "restart": "リスタート", "reload": "リロード",
    "refresh": "リフレッシュ", "patch": "パッチ", "hotfix": "ホットフィックス", "bugfix": "バグフィックス", "fix": "フィックス",
    "repair": "リペア", "maintenance": "メンテナンス", "cleanup": "クリーンアップ", "tuning": "チューニング",
    "calibration": "キャリブレーション", "adjustment": "アジャストメント", "modification": "モディフィケーション",
    "customization": "カスタマイゼーション", "personalization": "パーソナライゼーション", "localization": "ローカライゼーション",
    "internationalization": "インターナショナライゼーション", "globalization": "グローバライゼーション",
    "translation": "トランスレーション", "conversion": "コンバージョン", "transformation": "トランスフォーメーション",
    "evolution": "エボリューション", "revolution": "レボリューション", "innovation": "イノベーション",
    "invention": "インベンション", "creation": "クリエーション", "generation": "ジェネレーション",
    "manufacturing": "マニュファクチャリング", "assembly": "アッセンブリ", "construction": "コンストラクション",
    "building": "ビルディング", "foundation": "ファウンデーション", "infrastructure": "インフラストラクチャー",
    "platform": "プラットフォーム", "ecosystem": "エコシステム", "environment": "エンバイロンメント",
    "landscape": "ランドスケープ", "terrain": "テレイン", "geography": "ジオグラフィ", "hierarchy": "ハイエラルキー",
    "organization": "オーガナイゼーション", "arrangement": "アレンジメント", "composition": "コンポジション",
    "schema": "スキーマ", "blueprint": "ブループリント", "boilerplate": "ボイラープレート", "skeleton": "スケルトン",
    "scaffold": "スキャフォールド", "prototype": "プロトタイプ", "mockup": "モックアップ", "wireframe": "ワイヤーフレーム",
    "storyboard": "ストーリーボード", "persona": "ペルソナ", "journey": "ジャーニー", "interaction": "インタラクション",
    "interface": "インターフェース", "ui": "ユーアイ", "ux": "ユーエックス", "gui": "ジーユーアイ", "cli": "シーエルアイ",
    "tui": "ティーユーアイ", "cui": "シーユーアイ", "sdk": "エスディーケー", "ide": "アイディーイー",
    "compiler": "コンパイラー", "interpreter": "インタープリター", "runtime": "ランタイム",
    "virtual machine": "バーチャルマシン", "vm": "ブイエム", "snapshot": "スナップショット", "checkpoint": "チェックポイント",
    "savepoint": "セーブポイント", "transaction": "トランザクション", "commit": "コミット", "merge": "マージ",
    "branch": "ブランチ", "fork": "フォーク", "clone": "クローン", "repository": "リポジトリ", "workspace": "ワークスペース",
    "project": "プロジェクト", "dependency": "ディペンデンシー", "control": "コントロール", "node": "ノード",
    "leaf": "リーフ", "root": "ルート", "parent": "ペアレント", "child": "チャイルド", "sibling": "シブリング",
    "ancestor": "アンセスター", "descendant": "デセンダント", "inheritance": "インヘリタンス",
    "polymorphism": "ポリモーフィズム", "encapsulation": "エンカプスレーション", "abstraction": "アブストラクション",
    "aggregation": "アグリゲーション", "association": "アソシエーション", "relation": "リレーション",
    "relationship": "リレーションシップ", "binding": "バインディング", "mapping": "マッピング",
    "serialization": "シリアライゼーション", "deserialization": "デシリアライゼーション", "marshalling": "マーシャリング",
    "unmarshalling": "アンマーシャリング", "encoding": "エンコーディング", "decoding": "デコーディング",
    "compression": "コンプレッション", "decompression": "デコンプレッション", "hashing": "ハッシング",
    "permission": "パーミッション", "privilege": "プリビレッジ", "access": "アクセス", "firewall": "ファイアウォール",
    "load balancer": "ロードバランサー", "cluster": "クラスター", "instance": "インスタンス", "server": "サーバー",
    "client": "クライアント", "peer": "ピア", "endpoint": "エンドポイント", "socket": "ソケット", "port": "ポート",
    "packet": "パケット", "frame": "フレーム", "payload": "ペイロード", "trailer": "トレーラー", "sequence": "シークエンス",
    "acknowledgment": "アクノレッジメント", "timeout": "タイムアウト", "retry": "リトライ", "backoff": "バックオフ",
    "circuit breaker": "サーキットブレーカー", "bulkhead": "バルクヘッド", "throttling": "スロットリング",
    "rate limiting": "レートリミッティング", "caching": "キャッシング", "memoization": "メモイゼーション",
    "lazy loading": "レイジーローディング", "eager loading": "イーガーローディング", "prefetching": "プリフェッチング",
    "pagination": "ページネーション", "sorting": "ソーティング", "filtering": "フィルタリング", "searching": "サーチング",
    "indexing": "インデックシング", "partitioning": "パーティショニング", "sharding": "シャーディング",
    "mirroring": "ミラーリング", "disaster recovery": "ディザスターリカバリー", "high availability": "ハイアベイラビリティ",
    "fault tolerance": "フォルトトレランス", "redundancy": "リダンダンシー", "failover": "フェイルオーバー",
    "fallback": "フォールバック", "graceful degradation": "グレースフルデグラデーション",
    "progressive enhancement": "プログレッシブエンハンスメント", "feature flag": "フィーチャーフラグ", "toggle": "トグル",
    "parameter": "パラメーター", "argument": "アーギュメント", "constant": "コンスタント", "literal": "リテラル",
    "expression": "エクスプレッション", "statement": "ステートメント", "declaration": "デクラレーション",
    "definition": "デフィニション", "assignment": "アサインメント", "instantiation": "インスタンシエーション",
    "allocation": "アロケーション", "deallocation": "デアロケーション", "garbage collection": "ガベージコレクション",
    "memory management": "メモリーマネージメント", "reference counting": "リファレンスカウンティング",
    "weak reference": "ウィークリファレンス", "strong reference": "ストロングリファレンス", "pointer": "ポインター",
    "reference": "リファレンス", "handle": "ハンドル", "descriptor": "デスクリプター", "uuid": "ユーユーアイディー",
    "guid": "ジーユーアイディー", "fingerprint": "フィンガープリント", "namespace": "ネームスペース", "trait": "トレイト",
    "mixin": "ミックスイン", "delegate": "デリゲート", "callback": "コールバック", "closure": "クロージャー",
    "anonymous function": "アノニマスファンクション", "arrow function": "アローファンクション",
    "higher-order function": "ハイヤーオーダーファンクション", "pure function": "ピュアファンクション",
    "side effect": "サイドエフェクト", "immutable": "イミュータブル", "mutable": "ミュータブル",
    "readonly": "リードオンリー", "const": "コンスト", "let": "レット", "var": "バー", "final": "ファイナル",
    "static": "スタティック", "dynamic": "ダイナミック", "protected": "プロテクテッド", "internal": "インターナル",
    "virtual": "バーチャル", "override": "オーバーライド", "overload": "オーバーロード", "delegation": "デリゲーション",
    "dependency injection": "デペンデンシーインジェクション", "inversion of control": "インバージョンオブコントロール",
    "factory pattern": "ファクトリーパターン", "singleton pattern": "シングルトンパターン",
    "observer pattern": "オブザーバーパターン", "strategy pattern": "ストラテジーパターン",
    "command pattern": "コマンドパターン", "decorator pattern": "デコレーターパターン",
    "adapter pattern": "アダプターパターン", "facade pattern": "ファサードパターン", "proxy pattern": "プロキシパターン",
    "builder pattern": "ビルダーパターン", "mvc": "エムブイシー", "mvp": "エムブイピー", "mvvm": "エムブイブイエム",
    "redux": "リダックス", "flux": "フラックス", "reactive programming": "リアクティブプログラミング",
    "functional programming": "ファンクショナルプログラミング",
    "object-oriented programming": "オブジェクトオリエンテッドプログラミング",
    "procedural programming": "プロシージャルプログラミング", "declarative programming": "デクラレイティブプログラミング",
    "imperative programming": "インペラティブプログラミング", "event-driven programming": "イベントドリブンプログラミング",
    "aspect-oriented programming": "アスペクトオリエンテッドプログラミング",
    "test-driven development": "テストドリブンデベロップメント",
    "behavior-driven development": "ビヘイビアドリブンデベロップメント",
    "domain-driven design": "ドメインドリブンデザイン", "clean architecture": "クリーンアーキテクチャー",
    "hexagonal architecture": "ヘキサゴナルアーキテクチャー", "onion architecture": "オニオンアーキテクチャー",
    "layered architecture": "レイヤードアーキテクチャー", "microservices": "マイクロサービス", "monolith": "モノリス",
    "service-oriented architecture": "サービスオリエンテッドアーキテクチャー",
    "event-driven architecture": "イベントドリブンアーキテクチャー", "serverless": "サーバーレス",
    "edge computing": "エッジコンピューティング", "cloud computing": "クラウドコンピューティング",
    "distributed computing": "ディストリビューテッドコンピューティング", "parallel computing": "パラレルコンピューティング",
    "concurrent programming": "コンカレントプログラミング", "asynchronous programming": "アシンクロナスプログラミング",
    "synchronous programming": "シンクロナスプログラミング", "blocking": "ブロッキング",
    "non-blocking": "ノンブロッキング", "coroutine": "コルーチン", "fiber": "ファイバー", "actor model": "アクターモデル",
    "message passing": "メッセージパッシング", "shared memory": "シェアードメモリー", "lock": "ロック",
    "mutex": "ミューテックス", "semaphore": "セマフォ", "condition variable": "コンディションバリアブル",
    "atomic operation": "アトミックオペレーション", "race condition": "レースコンディション", "deadlock": "デッドロック",
    "livelock": "ライブロック", "starvation": "スターベーション", "priority inversion": "プライオリティインバージョン",
    "scheduler": "スケジューラー", "priority queue": "プライオリティキュー", "circular buffer": "サーキュラーバッファー",
    "ring buffer": "リングバッファー", "linked list": "リンクドリスト", "doubly linked list": "ダブリーリンクドリスト",
    "dynamic array": "ダイナミックアレイ", "hash table": "ハッシュテーブル", "hash map": "ハッシュマップ",
    "dictionary": "ディクショナリー", "set": "セット", "multiset": "マルチセット", "binary tree": "バイナリツリー",
    "binary search tree": "バイナリサーチツリー", "balanced tree": "バランスドツリー", "red-black tree": "レッドブラックツリー",
    "avl tree": "エーブイエルツリー", "b-tree": "ビーツリー", "trie": "トライ", "suffix tree": "サフィックスツリー",
    "directed graph": "ダイレクテッドグラフ", "undirected graph": "アンダイレクテッドグラフ",
    "weighted graph": "ウェイテッドグラフ", "adjacency list": "アジャセンシーリスト",
    "adjacency matrix": "アジャセンシーマトリックス", "breadth-first search": "ブレッドファーストサーチ",
    "depth-first search": "デプスファーストサーチ", "dijkstra": "ダイクストラ", "floyd-warshall": "フロイドワーシャル",
    "minimum spanning tree": "ミニマムスパニングツリー", "kruskal": "クラスカル", "prim": "プリム",
    "topological sort": "トポロジカルソート", "strongly connected components": "ストロングリーコネクテッドコンポーネンツ",
    "union-find": "ユニオンファインド", "disjoint set": "ディスジョイントセット", "bloom filter": "ブルームフィルター",
    "skip list": "スキップリスト", "fenwick tree": "フェンウィックツリー", "segment tree": "セグメントツリー",
    "suffix array": "サフィックスアレイ", "lru cache": "エルアールユーキャッシュ", "lfu cache": "エルエフユーキャッシュ",
    "fifo": "ファイフォ", "lifo": "ライフォ", "bubble sort": "バブルソート", "selection sort": "セレクションソート",
    "insertion sort": "インサーションソート", "merge sort": "マージソート", "quick sort": "クイックソート",
    "heap sort": "ヒープソート", "radix sort": "ラディックスソート", "counting sort": "カウンティングソート",
    "bucket sort": "バケットソート", "tim sort": "ティムソート", "intro sort": "イントロソート",
    "binary search": "バイナリサーチ", "linear search": "リニアサーチ", "interpolation search": "インターポレーションサーチ",
    "exponential search": "エクスポネンシャルサーチ", "ternary search": "ターナリーサーチ",
    "dynamic programming": "ダイナミックプログラミング", "tabulation": "タビュレーション",
    "greedy algorithm": "グリーディアルゴリズム", "divide and conquer": "ディバイドアンドコンカー",
    "backtracking": "バックトラッキング", "branch and bound": "ブランチアンドバウンド", "brute force": "ブルートフォース",
    "exhaustive search": "エクゾースティブサーチ", "approximation algorithm": "アプロキシメーションアルゴリズム",
    "randomized algorithm": "ランダマイズドアルゴリズム", "monte carlo": "モンテカルロ", "las vegas": "ラスベガス",
    "genetic algorithm": "ジェネティックアルゴリズム", "simulated annealing": "シミュレーテッドアニーリング",
    "particle swarm optimization": "パーティクルスウォームオプティマイゼーション",
    "ant colony optimization": "アントコロニーオプティマイゼーション", "machine learning": "マシンラーニング",
    "artificial intelligence": "アーティフィシャルインテリジェンス", "deep learning": "ディープラーニング",
    "neural network": "ニューラルネットワーク", "convolutional neural network": "コンボリューショナルニューラルネットワーク",
    "recurrent neural network": "リカレントニューラルネットワーク", "long short-term memory": "ロングショートタームメモリー",
    "attention mechanism": "アテンションメカニズム", "self-attention": "セルフアテンション",
    "multi-head attention": "マルチヘッドアテンション", "autoencoder": "オートエンコーダー",
    "variational autoencoder": "バリエーショナルオートエンコーダー",
    "generative adversarial network": "ジェネレーティブアドバーサリアルネットワーク",
    "discriminator": "ディスクリミネーター", "generator": "ジェネレーター", "supervised learning": "スーパーバイズドラーニング",
    "unsupervised learning": "アンスーパーバイズドラーニング", "reinforcement learning": "リインフォースメントラーニング",
    "semi-supervised learning": "セミスーパーバイズドラーニング", "self-supervised learning": "セルフスーパーバイズドラーニング",
    "few-shot learning": "フューショットラーニング", "zero-shot learning": "ゼロショットラーニング",
    "one-shot learning": "ワンショットラーニング", "transfer learning": "トランスファーラーニング",
    "meta-learning": "メタラーニング", "online learning": "オンラインラーニング", "offline learning": "オフラインラーニング",
    "batch learning": "バッチラーニング", "incremental learning": "インクリメンタルラーニング",
    "continual learning": "コンティニュアルラーニング", "lifelong learning": "ライフロングラーニング",
    "catastrophic forgetting": "カタストロフィックフォーゲッティング", "overfitting": "オーバーフィッティング",
    "underfitting": "アンダーフィッティング", "bias": "バイアス", "variance": "バリアンス",
    "bias-variance tradeoff": "バイアスバリアンストレードオフ", "regularization": "レギュラライゼーション",
    "dropout": "ドロップアウト", "batch normalization": "バッチノーマライゼーション",
    "layer normalization": "レイヤーノーマライゼーション", "weight decay": "ウェイトディケイ",
    "early stopping": "アーリーストッピング", "cross-validation": "クロスバリデーション", "k-fold": "ケーフォールド",
    "stratified": "ストラティファイド", "train-test split": "トレインテストスプリット",
    "validation set": "バリデーションセット", "test set": "テストセット", "training set": "トレーニングセット",
    "feature engineering": "フィーチャーエンジニアリング", "feature selection": "フィーチャーセレクション",
    "feature extraction": "フィーチャーエクストラクション", "dimensionality reduction": "ディメンショナリティリダクション",
    "principal component analysis": "プリンシパルコンポーネントアナリシス",
    "linear discriminant analysis": "リニアディスクリミナントアナリシス", "t-sne": "ティーエスエヌイー",
    "umap": "ユーマップ", "clustering": "クラスタリング", "k-means": "ケーミーンズ",
    "hierarchical clustering": "ハイエラルキカルクラスタリング", "dbscan": "ディービースキャン",
    "gaussian mixture model": "ガウシアンミックスチャーモデル",
    "expectation maximization": "エクスペクテーションマキシマイゼーション", "classification": "クラシフィケーション",
    "regression": "リグレッション", "linear regression": "リニアリグレッション",
    "logistic regression": "ロジスティックリグレッション", "polynomial regression": "ポリノミアルリグレッション",
    "ridge regression": "リッジリグレッション", "lasso regression": "ラッソリグレッション",
    "elastic net": "エラスティックネット", "support vector machine": "サポートベクターマシン",
    "kernel method": "カーネルメソッド", "radial basis function": "ラディアルベイシスファンクション",
    "polynomial kernel": "ポリノミアルカーネル", "gaussian kernel": "ガウシアンカーネル",
    "decision tree": "デシジョンツリー", "random forest": "ランダムフォレスト",
    "gradient boosting": "グラディエントブースティング", "xgboost": "エックスジーブースト",
    "lightgbm": "ライトジービーエム", "catboost": "キャットブースト", "adaboost": "アダブースト",
    "bagging": "バッギング", "boosting": "ブースティング", "ensemble method": "アンサンブルメソッド",
    "voting classifier": "ボーティングクラシファイアー", "stacking": "スタッキング", "blending": "ブレンディング",
    "naive bayes": "ナイーブベイズ", "k-nearest neighbors": "ケーニアレストネイバーズ",
    "distance metric": "ディスタンスメトリック", "euclidean distance": "ユークリディアンディスタンス",
    "manhattan distance": "マンハッタンディスタンス", "cosine similarity": "コサインシミラリティ",
    "jaccard similarity": "ジャッカードシミラリティ", "hamming distance": "ハミングディスタンス",
    "edit distance": "エディットディスタンス", "levenshtein distance": "レーベンシュタインディスタンス",
    "natural language processing": "ナチュラルランゲージプロセッシング", "text mining": "テキストマイニング",
    "sentiment analysis": "センチメントアナリシス", "named entity recognition": "ネームドエンティティレコグニション",
    "part-of-speech tagging": "パートオブスピーチタギング", "parsing": "パージング",
    "dependency parsing": "ディペンデンシーパージング", "constituency parsing": "コンスティチュエンシーパージング",
    "semantic analysis": "セマンティックアナリシス", "word embedding": "ワードエンベディング", "word2vec": "ワードツーベック",
    "glove": "グローブ", "fasttext": "ファストテキスト", "elmo": "エルモ", "bert": "バート", "gpt": "ジーピーティー",
    "attention": "アテンション", "tokenization": "トークナイゼーション", "stemming": "ステミング",
    "lemmatization": "レマタイゼーション", "stopwords": "ストップワーズ", "n-gram": "エヌグラム",
    "bag of words": "バッグオブワーズ", "tf-idf": "ティーエフアイディーエフ", "topic modeling": "トピックモデリング",
    "latent dirichlet allocation": "レイテントディリクレアロケーション", "computer vision": "コンピュータービジョン",
    "image processing": "イメージプロセッシング", "image recognition": "イメージレコグニション",
    "object detection": "オブジェクトデテクション", "face recognition": "フェイスレコグニション",
    "optical character recognition": "オプティカルキャラクターレコグニション",
    "image segmentation": "イメージセグメンテーション", "edge detection": "エッジデテクション",
    "feature detection": "フィーチャーデテクション", "corner detection": "コーナーデテクション",
    "histogram": "ヒストグラム", "gaussian filter": "ガウシアンフィルター", "median filter": "メディアンフィルター",
    "bilateral filter": "バイラテラルフィルター", "sobel filter": "ソーベルフィルター",
    "canny edge detector": "キャニーエッジデテクター", "harris corner detector": "ハリスコーナーデテクター",
    "sift": "シフト", "surf": "サーフ", "orb": "オーアールビー", "hough transform": "ハフトランスフォーム",
    "watershed": "ウォーターシェッド", "morphological operations": "モーフォロジカルオペレーションズ",
    "erosion": "エロージョン", "dilation": "ダイレーション", "opening": "オープニング", "closing": "クロージング",
    "proxy": "プロキシ",
}

ENGLISH_TO_KATAKANA = {k.lower(): v for k, v in RAW_ENGLISH_TO_KATAKANA.items()}

# --- 変換ロジックの追加 ---
# パフォーマンスのために、正規表現パターンを事前にコンパイル
# キーを長い順にソート（例："virtual machine" が "virtual" より先にマッチするように）
_sorted_keys = sorted(ENGLISH_TO_KATAKANA.keys(), key=len, reverse=True)
_conversion_pattern = re.compile(
    r'\b(' + '|'.join(re.escape(key) for key in _sorted_keys) + r')\b',
    re.IGNORECASE
)

def _replace_func(match: re.Match) -> str:
    """re.sub用の置換コールバック関数"""
    word = match.group(0).lower()
    return ENGLISH_TO_KATAKANA.get(word, match.group(0))

def convert_english_to_katakana(text: str) -> str:
    """テキスト内の英単語をカタカナに変換する"""
    return _conversion_pattern.sub(_replace_func, text)
# --- 変換ロジックの追加ここまで ---

# MCPサーバーインスタンス作成
server = Server("voicevox")

class VoicevoxClient:
    """VOICEVOX APIクライアント"""

    def __init__(self, base_url: str = VOICEVOX_API_BASE):
        self.base_url = base_url

    async def get_speakers(self) -> List[Dict[str, Any]]:
        """話者一覧を取得"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/speakers") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        logger.error(f"VOICEVOX API error: {response.status}")
                        return []
        except Exception as e:
            logger.error(f"VOICEVOX connection error: {e}")
            return []

    async def synthesize_speech(self, text: str, speaker: int = 1, save_file: bool = False, play_audio: bool = False) -> Dict[str, Any]:
        """音声合成を実行"""
        try:
            async with aiohttp.ClientSession() as session:
                # まず音声クエリを作成
                params = {"text": text, "speaker": speaker}
                async with session.post(f"{self.base_url}/audio_query", params=params) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"Audio query failed: {response.status} - {error_text}")
                        raise Exception(f"Audio query failed: {response.status} - {error_text}")
                    query = await response.json()

                # 音声合成を実行
                params = {"speaker": speaker}
                async with session.post(
                    f"{self.base_url}/synthesis",
                    params=params,
                    json=query,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        audio_data = await response.read()

                        result = {
                            "text": text,
                            "speaker": speaker,
                            "audio_size": len(audio_data),
                            "saved_file": None,
                            "played": False
                        }

                        # ファイル保存
                        if save_file:
                            filename = self._generate_filename(text, speaker)
                            filepath = os.path.join(AUDIO_DIR, filename)

                            with open(filepath, 'wb') as f:
                                f.write(audio_data)

                            result["saved_file"] = filepath
                            logger.info(f"Audio saved to: {filepath}")

                        # 音声再生
                        if play_audio:
                            if save_file and result["saved_file"]:
                                # 保存されたファイルを再生
                                play_success = await self._play_audio_file(result["saved_file"])
                            else:
                                # 一時ファイルを作成して再生
                                with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_file:
                                    temp_file.write(audio_data)
                                    temp_path = temp_file.name

                                play_success = await self._play_audio_file(temp_path)

                                # 一時ファイルを削除
                                try:
                                    os.unlink(temp_path)
                                except:
                                    pass

                            result["played"] = play_success

                        return result
                    else:
                        error_text = await response.text()
                        logger.error(f"Synthesis failed: {response.status} - {error_text}")
                        raise Exception(f"Synthesis failed: {response.status} - {error_text}")

        except Exception as e:
            logger.error(f"Speech synthesis error: {e}")
            raise

    def _generate_filename(self, text: str, speaker: int) -> str:
        """ファイル名を生成"""
        # テキストを安全なファイル名に変換
        safe_text = "".join(c for c in text[:20] if c.isalnum() or c in (' ', '-', '_')).rstrip()
        if not safe_text:
            safe_text = "audio"

        # 日時とスピーカーIDを追加
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_text}_sp{speaker}_{timestamp}.wav"

        return filename

    async def _play_audio_file(self, filepath: str) -> bool:
        """音声ファイルを再生"""
        try:
            system = platform.system()

            if system == "Darwin":  # macOS
                cmd = ["afplay", filepath]
            elif system == "Linux":
                # Linuxの場合、利用可能なプレイヤーを試す
                players = ["aplay", "paplay", "play"]
                cmd = None
                for player in players:
                    if subprocess.run(["which", player], capture_output=True).returncode == 0:
                        cmd = [player, filepath]
                        break
                if not cmd:
                    logger.error("No audio player found on Linux. Please install 'alsa-utils' (for aplay) or 'sox' (for play).")
                    return False
            elif system == "Windows":
                # Windowsの場合
                cmd = ["powershell", "-c", f"(New-Object Media.SoundPlayer '{filepath}').PlaySync()"]
            else:
                logger.error(f"Unsupported system: {system}")
                return False

            # 非同期で音声再生
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.info(f"Audio played successfully: {filepath}")
                return True
            else:
                logger.error(f"Audio playback failed with return code: {process.returncode}")
                logger.error(f"stderr: {stderr.decode(errors='ignore')}")
                return False

        except Exception as e:
            logger.error(f"Audio playback error: {e}")
            return False

# VOICEVOXクライアントインスタンス
voicevox = VoicevoxClient()

@server.list_tools()
async def handle_list_tools() -> List[types.Tool]:
    """利用可能なツールをリスト"""
    return [
        types.Tool(
            name="synthesize_speech",
            description="VOICEVOXを使用してテキストを音声に変換します。テキスト内の英単語は自動的にカタカナに変換されます。",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "音声に変換するテキスト"
                    },
                    "speaker": {
                        "type": "integer",
                        "description": "話者ID（デフォルト: 1）",
                        "default": 1
                    },
                    "save_file": {
                        "type": "boolean",
                        "description": "音声ファイルを保存するかどうか（デフォルト: false）",
                        "default": False
                    },
                    "play_audio": {
                        "type": "boolean",
                        "description": "音声を再生するかどうか（デフォルト: false）",
                        "default": False
                    }
                },
                "required": ["text"]
            }
        ),
        types.Tool(
            name="get_speakers",
            description="利用可能な話者一覧を取得します",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="check_voicevox_status",
            description="VOICEVOX APIの動作状況を確認します",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="list_audio_files",
            description="保存された音声ファイル一覧を表示します",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="play_audio_file",
            description="指定した音声ファイルを再生します",
            inputSchema={
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "再生する音声ファイル名"
                    }
                },
                "required": ["filename"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> List[types.TextContent]:
    """ツール呼び出しを処理"""

    if name == "synthesize_speech":
        original_text = arguments.get("text", "")
        speaker = arguments.get("speaker", 1)
        save_file = arguments.get("save_file", False)
        play_audio = arguments.get("play_audio", False)

        if not original_text:
            return [types.TextContent(
                type="text",
                text="エラー: テキストが指定されていません。"
            )]

        # 英語をカタカナに変換
        converted_text = convert_english_to_katakana(original_text)
        logger.info(f"Original text: '{original_text}'")
        logger.info(f"Converted text for TTS: '{converted_text}'")

        try:
            # 変換後のテキストで音声合成
            result = await voicevox.synthesize_speech(converted_text, speaker, save_file, play_audio)

            message = f"音声合成が完了しました。\n"
            message += f"原文: {original_text}\n"
            message += f"読み上げテキスト: {result['text']}\n"
            message += f"話者ID: {result['speaker']}\n"
            message += f"音声データサイズ: {result['audio_size']} bytes\n"

            if result['saved_file']:
                message += f"保存ファイル: {result['saved_file']}\n"

            if play_audio:
                if result['played']:
                    message += "音声再生: ✅ 再生完了"
                else:
                    message += "音声再生: ❌ 再生失敗"

            return [types.TextContent(
                type="text",
                text=message
            )]
        except Exception as e:
            return [types.TextContent(
                type="text",
                text=f"音声合成エラー: {str(e)}"
            )]

    elif name == "get_speakers":
        try:
            speakers = await voicevox.get_speakers()
            if speakers:
                speaker_list = []
                for speaker in speakers:
                    name = speaker.get("name", "不明")
                    speaker_uuid = speaker.get("speaker_uuid", "")
                    styles = speaker.get("styles", [])

                    speaker_info = f"話者: {name} (UUID: {speaker_uuid})"
                    for style in styles:
                        style_name = style.get("name", "")
                        style_id = style.get("id", "")
                        speaker_info += f"\n  - {style_name} (ID: {style_id})"

                    speaker_list.append(speaker_info)

                return [types.TextContent(
                    type="text",
                    text="利用可能な話者一覧:\n\n" + "\n\n".join(speaker_list)
                )]
            else:
                return [types.TextContent(
                    type="text",
                    text="話者一覧の取得に失敗しました。VOICEVOXが起動していることを確認してください。"
                )]
        except Exception as e:
            return [types.TextContent(
                type="text",
                text=f"話者一覧取得エラー: {str(e)}"
            )]

    elif name == "check_voicevox_status":
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{VOICEVOX_API_BASE}/version") as response:
                    if response.status == 200:
                        version_info = await response.json()
                        return [types.TextContent(
                            type="text",
                            text=f"VOICEVOX API接続成功\nバージョン: {version_info if isinstance(version_info, str) else version_info.get('version', '不明')}\n音声保存ディレクトリ: {AUDIO_DIR}"
                        )]
                    else:
                        return [types.TextContent(
                            type="text",
                            text=f"VOICEVOX API接続エラー (ステータス: {response.status})"
                        )]
        except Exception as e:
            return [types.TextContent(
                type="text",
                text=f"VOICEVOX接続エラー: {str(e)}\nVOICEVOXが http://127.0.0.1:50021 で起動していることを確認してください。"
            )]

    elif name == "list_audio_files":
        try:
            if os.path.exists(AUDIO_DIR):
                files = [f for f in os.listdir(AUDIO_DIR) if f.endswith('.wav')]
                if files:
                    files.sort(key=lambda f: os.path.getmtime(os.path.join(AUDIO_DIR, f)), reverse=True)  # 更新日時でソート
                    file_list = []
                    for filename in files[:20]: # 最新20件のみ表示
                        filepath = os.path.join(AUDIO_DIR, filename)
                        stat = os.stat(filepath)
                        size = stat.st_size
                        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                        file_list.append(f"{filename} ({size:,} bytes, {mtime})")

                    message = f"保存された音声ファイル一覧 ({len(files)}件中、最新{len(file_list)}件):\n\n" + "\n".join(file_list)
                    return [types.TextContent(type="text", text=message)]
                else:
                    return [types.TextContent(
                        type="text",
                        text="保存された音声ファイルはありません。"
                    )]
            else:
                return [types.TextContent(
                    type="text",
                    text=f"音声保存ディレクトリが存在しません: {AUDIO_DIR}"
                )]
        except Exception as e:
            return [types.TextContent(
                type="text",
                text=f"ファイル一覧取得エラー: {str(e)}"
            )]

    elif name == "play_audio_file":
        filename = arguments.get("filename", "")
        if not filename:
            return [types.TextContent(
                type="text",
                text="エラー: ファイル名が指定されていません。"
            )]

        filepath = os.path.join(AUDIO_DIR, filename)
        if not os.path.exists(filepath):
            return [types.TextContent(
                type="text",
                text=f"エラー: ファイルが見つかりません: {filename}"
            )]

        try:
            play_success = await voicevox._play_audio_file(filepath)
            if play_success:
                return [types.TextContent(
                    type="text",
                    text=f"音声ファイルを再生しました: {filename}"
                )]
            else:
                return [types.TextContent(
                    type="text",
                    text=f"音声ファイルの再生に失敗しました: {filename}"
                )]
        except Exception as e:
            return [types.TextContent(
                type="text",
                text=f"音声再生エラー: {str(e)}"
            )]

    else:
        raise ValueError(f"不明なツール: {name}")

async def main():
    """メインエントリーポイント"""
    try:
        logger.info("VOICEVOX MCP Server starting...")

        # stdio transportを使用してサーバーを実行
        from mcp.server.stdio import stdio_server

        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                InitializationOptions(
                    server_name="voicevox",
                    server_version="1.1.0", # バージョンアップ
                    capabilities=server.get_capabilities(
                        notification_options=NotificationOptions(),
                        experimental_capabilities={}
                    )
                )
            )
    except Exception as e:
        logger.error(f"Server error: {e}")
        raise

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
