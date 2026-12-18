"""Exercise provider -> local list -> Qt and loopback HTTP without a live account."""
import json
import os
import tempfile
import unittest
from dataclasses import asdict
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from api import ChzzkAPI, APIError
from bridge import LocalExtensionBridge
from core import Rule
from main import Window
from modern_ui import GameCatalogDialog
from storage import (chzzk_catalog_cache_file, data_dir, load_game_list, normalize_config,
                     remember_game_results)
from worker import Worker


GAME = {'categoryId': 'Hollow_Knight', 'categoryValue': '할로우 나이트', 'categoryType': 'GAME'}
OTHER = {'categoryId': 'Minecraft', 'categoryValue': '마인크래프트', 'categoryType': 'GAME'}
SPORT = {'categoryId': 'football', 'categoryValue': '축구', 'categoryType': 'SPORTS'}


class WithLocalData(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {'LOCALAPPDATA': temp.name})
        env.start()
        self.addCleanup(env.stop)

    def make_worker(self, bridge=None, **options):
        worker = Worker({'steam_lookup_enabled': False, **options}, bridge)
        self.addCleanup(worker.drop_client)
        self.addCleanup(worker.chzzk_open.close)
        self.addCleanup(worker.steam.close)
        return worker


class GameListTests(WithLocalData):
    def test_studio_results_survive_restart_without_private_fields_or_other_types(self):
        api = ChzzkAPI('a' * 32, Mock())
        self.addCleanup(api.close)
        response = {'results': [dict(GAME, channel='private', posterImageUrl='unused'), SPORT, GAME]}
        with patch.object(api, 'search_catalog', return_value=[]), \
                patch.object(api, 'bridge_request', return_value=response) as request:
            api.search('나이트')
        self.assertEqual(request.call_args.args[0], 'search_categories')
        self.assertEqual(load_game_list(), [GAME])
        self.assertEqual(json.loads((data_dir() / 'game_search.json').read_text(encoding='utf-8')), {'data': [GAME]})

    def test_studio_titles_beyond_ranking_limit_are_browsable_only(self):
        api = ChzzkAPI('a' * 32, Mock())
        self.addCleanup(api.close)
        results = [dict(GAME, categoryId=str(i)) for i in range(13)]
        with patch.object(api, 'search_catalog', return_value=[GAME]), \
                patch.object(api, 'bridge_request', return_value={'results': results}):
            ranked = api.search('Hollow Knight')
        self.assertNotIn('12', [r['categoryId'] for r in ranked])
        self.assertIn(results[-1], load_game_list())

    def test_public_pages_without_channel_merge_with_search_cache(self):
        worker = self.make_worker()
        events = []
        worker.event.connect(events.append)
        remember_game_results([GAME])
        first = {'data': [OTHER, SPORT], 'page': {'next': {'cursor': 'next'}}}
        second = {'data': [dict(GAME, categoryValue='old'), OTHER, {}]}
        pages = [Mock(status_code=200, json=Mock(return_value={'code': 200, 'content': page}))
                 for page in (first, second)]
        with patch('api.requests.Session.get', side_effect=pages) as get:
            worker.command('game_catalog', {'request': '1', 'keyword': ''})
        self.assertEqual(get.call_args.kwargs['params']['cursor'], 'next')
        self.assertFalse(events[-1]['offline'])
        self.assertEqual(load_game_list(), [OTHER, GAME])
        self.assertIsNone(worker.api)
        with patch.object(ChzzkAPI, '_load_unofficial_chzzk_catalog', side_effect=APIError('offline')), \
                patch.object(ChzzkAPI, '_load_dico_catalog_fallback', side_effect=APIError('offline')):
            worker.command('game_catalog', {'request': '2', 'keyword': ''})
        self.assertTrue(events[-1]['offline'])
        self.assertEqual(load_game_list(), [OTHER, GAME])

    def test_damaged_cache_and_readonly_storage_do_not_break_search(self):
        chzzk_catalog_cache_file().write_text('broken', encoding='utf-8')
        (data_dir() / 'game_search.json').write_text('{"data":[null,{}]}', encoding='utf-8')
        self.assertEqual(load_game_list(), [])
        api = ChzzkAPI(None, None)
        self.addCleanup(api.close)
        official = Mock(configured=True)
        official.search_categories.return_value = [GAME]
        with patch('storage.Path.write_text', side_effect=PermissionError('read only')):
            self.assertEqual(api.search('Hollow Knight', official)[0]['categoryId'], GAME['categoryId'])
        remember_game_results([GAME, None, {}, SPORT])
        remember_game_results([dict(GAME, categoryValue='정정된 제목')])
        self.assertEqual(load_game_list(), [dict(GAME, categoryValue='정정된 제목')])


class GameApiTests(WithLocalData):
    def setUp(self):
        super().setUp()
        self.bridge = LocalExtensionBridge(port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)
        self.url = f'http://127.0.0.1:{self.bridge.server.server_port}/api/v1/games'

    def get(self, path='', headers=None):
        req = Request(self.url + path, headers=headers or {})
        with urlopen(req, timeout=3) as response:
            return json.load(response)

    def test_local_paging_search_and_request_boundaries(self):
        self.assertEqual(self.get(), {'total': 0, 'items': []})
        remember_game_results([GAME, SPORT, OTHER])
        self.assertEqual(self.get('?limit=1&offset=1'), {'total': 2, 'items': [GAME]})
        for q in ('할로우나이트', 'HOLLOW knight'):
            self.assertEqual(self.get('?' + urlencode({'q': q})), {'total': 1, 'items': [GAME]})
        for path in ('?limit=201', '?offset=-1', '?limit=x', '?limit=1&limit=2', '?q=' + 'a' * 101):
            with self.assertRaises(HTTPError) as error:
                self.get(path)
            self.assertEqual(error.exception.code, 400)
        for headers in ({'Origin': 'https://example.org'}, {'Host': 'example.org'}, {'Sec-Fetch-Site': 'cross-site'}):
            with self.assertRaises(HTTPError) as error:
                self.get('/running', headers)
            self.assertEqual(error.exception.code, 403)
        self.assertFalse(self.bridge.connected)
        self.assertTrue(self.bridge.commands.empty())

    def test_detect_localize_search_exit_and_relaunch(self):
        worker = self.make_worker(self.bridge, channel='a'*32)
        worker.mapper.entries = {'minecraft.exe': [{'name': 'Minecraft', 'id': 'discord-id', 'aliases': []}]}
        worker.chzzk_open = Mock(configured=True)
        worker.chzzk_open.search_categories.return_value = [OTHER, SPORT]
        with patch('worker.process_names', return_value=['Minecraft.exe', 'python.exe']), \
                patch.object(worker.mapper, 'ensure_index', return_value={}):
            worker.refresh_processes(force=True)
            self.assertEqual(self.get('/running')['items'][0]['name'], 'Minecraft')
            worker.maybe_sync_auto(1000)
        self.assertEqual(self.get('/running'), {'total': 1, 'items': [
            {'originalName': 'Minecraft', 'name': '마인크래프트', 'stage': '연결 완료',
             'categoryId': 'Minecraft', 'categoryValue': '마인크래프트'}]})
        self.assertEqual(self.get()['items'], [OTHER])
        self.assertEqual(worker.config['auto_rules'][0]['game_name'], 'Minecraft')
        worker.pipeline.snapshot([])
        self.assertEqual(self.get('/running')['total'], 0)
        with patch('worker.process_names', return_value=['Minecraft.exe']):
            worker.refresh_processes(force=True)
        self.assertEqual(self.get('/running')['items'][0]['stage'], '감지됨')
        self.assertEqual(self.get('/running')['items'][0]['name'], '마인크래프트')
        worker.chzzk_open.search_categories.assert_called_once()

    def test_cached_title_only_is_never_a_rule_and_ambiguous_ids_are_ignored(self):
        worker = self.make_worker(self.bridge)
        worker.mapper.entries = {'knight.exe': [{'id': 'x', 'name': 'Hollow Knight'}]}
        remember_game_results([GAME])
        with patch('worker.process_names', return_value=['knight.exe']):
            worker.refresh_processes(force=True)
            row = self.get('/running')['items'][0]
            self.assertEqual(row['name'], '할로우 나이트')
            self.assertEqual(row['categoryId'], '')
            self.assertFalse(worker.effective_rules())
            worker.pipeline.snapshot([])
            remember_game_results([dict(GAME, categoryId='HollowKnight', categoryValue='다른 게임')])
            worker.refresh_processes(force=True)
            self.assertEqual(self.get('/running')['items'][0]['name'], 'Hollow Knight')

    def test_saved_rule_gaining_discord_id_does_not_duplicate_the_game(self):
        rule = Rule('Minecraft.exe', 'Minecraft', '마인크래프트', game_name='Minecraft')
        worker = self.make_worker(self.bridge, rules=[asdict(rule)])
        with patch('worker.process_names', return_value=['Minecraft.exe']):
            worker.refresh_processes(force=True)
            worker.mapper.entries = {'minecraft.exe': [{'id': 'discord-id', 'name': 'Minecraft'}]}
            worker.refresh_processes(force=True)
        self.assertEqual(self.get('/running')['total'], 1)
        self.assertEqual(list(worker.pipeline.states), ['discord-id'])

    def test_two_games_independent_and_non_game_mapping_does_not_rename(self):
        rules = [Rule('A.exe', 'football', '축구', 'SPORTS', 'Sports Game'),
                 Rule('B.exe', 'Minecraft', '마인크래프트', 'GAME', 'Minecraft')]
        worker = self.make_worker(self.bridge, rules=[asdict(r) for r in rules])
        with patch('worker.process_names', return_value=['A.exe', 'B.exe']):
            worker.refresh_processes(force=True)
        self.assertEqual({r['name'] for r in self.get('/running')['items']}, {'Sports Game', '마인크래프트'})
        worker.pipeline.snapshot(['B.exe'])
        self.assertEqual(self.get('/running')['total'], 1)
        self.assertEqual(self.get('/running')['items'][0]['originalName'], 'Minecraft')


class GameCatalogUiTests(WithLocalData):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_local_filter_remote_search_and_canonical_names(self):
        remember_game_results([GAME])
        window = Window(normalize_config({'autostart': False}), preview=True)
        self.addCleanup(window.deleteLater)
        dialog = GameCatalogDialog(window)
        self.addCleanup(dialog.reject)
        dialog.show()
        self.app.processEvents()
        dialog.query.setText('할로우')
        self.assertEqual(dialog.model.index(0, 1).data(), 'Hollow_Knight')
        dialog.query.setText('mc')
        self.assertEqual(dialog.model.rowCount(), 0)
        with patch.object(window.worker, 'submit', side_effect=window.worker.command), \
                patch.object(window.worker, 'chzzk_open', Mock(configured=True)) as official:
            official.search_categories.return_value = [OTHER, SPORT]
            dialog.search.click()
        self.assertEqual(dialog.model.index(0, 0).data(), '마인크래프트')
        dialog.query.clear()
        self.assertEqual(dialog.model.rowCount(), 2)
        window.on_event({'kind': 'detected_games', 'data': ['Minecraft.exe'],
                         'game_details': {'minecraft.exe': {'name': 'Minecraft'}}})
        window.on_event({'kind': 'pipeline_state', 'data': {'key': 'discord-id', 'game_name': 'Minecraft',
            'process': 'Minecraft.exe', 'localized_name': '마인크래프트', 'stage': '연결 완료', 'running': True}})
        self.assertEqual(window.dashboard_game.text(), '마인크래프트')
        remember_game_results([dict(GAME, categoryId='extra', categoryValue='추가 게임')])
        window.worker.emit('pipeline_state', data=dict(window.runtime_games['discord-id'], stage='검증 중'))
        self.assertEqual(dialog.model.rowCount(), 3)
        for query in ('Mine', '마인'):
            window.rule_filter.setText(query)
            self.assertEqual(window.game_model.rowCount(), 1)
            self.assertEqual(window.game_model.index(0, 0).data(), '마인크래프트')
            self.assertEqual(window.game_model.rows[0]['game'], 'Minecraft')
