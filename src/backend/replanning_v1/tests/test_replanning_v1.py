import copy
import json
import tempfile
import unittest
from pathlib import Path
from jsonschema import ValidationError
import pandas as pd
from src.backend.replanning_v1.state_manager import SimulatedState,digest_table
from src.backend.replanning_v1.simulate_event import load_event
from src.backend.replanning_v1.run_simulation_v1 import checked, check_reference, output_directory
from src.backend.replanning_v1.compare_plans import compare

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=json.loads((ROOT/'scenarios/s037_dynamic_scenario.json').read_text())
ARCHIVED_RUN = ROOT / 'results' / 'windows_run_01'


class ReplanningTests(unittest.TestCase):
    def sample(self):
        frame=pd.DataFrame([dict(inventory_id='I001',warehouse_id='W023',product_id='P050',
            quantity_on_hand=1180,reserved_quantity=118,available_quantity=1062,
            safety_stock=100,last_updated_date='2027-01-01')])
        return {'inventory':frame}

    def test_schema_and_event_time(self):
        checked('event',FIXTURE)
        self.assertEqual(load_event(FIXTURE,'2027-01-01')['units_lost'],962)

    def test_event_requires_a_complete_timestamp_and_payload(self):
        incomplete = copy.deepcopy(FIXTURE)
        incomplete['event']['event_time'] = '2027-01-01'
        with self.assertRaises(ValidationError):
            load_event(incomplete)
        with self.assertRaises(ValidationError):
            load_event({'scenario': FIXTURE['scenario']})

    def test_event_before_plan_rejected(self):
        altered=copy.deepcopy(FIXTURE)
        altered['event']['event_time']='2027-01-01T08:59:00'
        with self.assertRaises(ValueError):load_event(altered,'2027-01-01')

    def test_cross_day_rejected(self):
        altered=copy.deepcopy(FIXTURE)
        altered['event']['event_time']='2027-01-02T09:05:00'
        with self.assertRaises(ValueError):load_event(altered,'2027-01-01')

    def test_offsets_use_the_recommendation_day(self):
        altered = copy.deepcopy(FIXTURE)
        altered['event']['initial_recommendation_time'] = '2027-01-01T09:00:00+05:30'
        with self.assertRaisesRegex(ValueError, 'offsets on both'):
            load_event(altered)
        altered['event']['event_time'] = '2027-01-01T03:35:00Z'
        self.assertEqual(load_event(altered), altered['event'])
        altered['event']['event_time'] = '2027-01-01T20:00:00Z'
        with self.assertRaisesRegex(ValueError, 'same-day'):
            load_event(altered)

    def test_unknown_event_rejected(self):
        altered=copy.deepcopy(FIXTURE)
        altered['event']['event_type']='factory_fire'
        with self.assertRaises(Exception):load_event(altered,'2027-01-01')

    def test_output_rejects_live_and_archived_input_locations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for blocked in (
                'src/backend/orchestration_v1/run', 'src/backend/forecasting_v2/run',
                'src/backend/replanning_v1/results/run', 'Step8/run', 'Step7_V2/run', 'dataset/run',
            ):
                with self.subTest(blocked=blocked), self.assertRaisesRegex(ValueError, 'frozen inputs'):
                    output_directory(root / blocked, root, root / 'dataset')
            output = root / 'src/backend/replanning_v1/my_run'
            self.assertEqual(output_directory(output, root, root / 'dataset'), output)
            self.assertFalse(output.exists())

    def test_stock_loss_keeps_original_and_accounting(self):
        original=self.sample();before=digest_table(original['inventory'])
        state=SimulatedState(original,'2027-01-01')
        result=state.apply_inventory_loss(FIXTURE['event'])
        state.verify_isolation();checked('state',result)
        self.assertEqual(before,digest_table(original['inventory']))
        self.assertEqual(int(state.tables['inventory'].at[0,'quantity_on_hand']),218)
        self.assertEqual(int(state.tables['inventory'].at[0,'available_quantity']),100)
        self.assertEqual(int(state.tables['inventory'].at[0,'reserved_quantity']),118)

    def test_no_double_application(self):
        state=SimulatedState(self.sample(),'2027-01-01');state.apply_inventory_loss(FIXTURE['event'])
        with self.assertRaises(ValueError):state.apply_inventory_loss(FIXTURE['event'])

    def test_oversize_loss_rejected(self):
        e=copy.deepcopy(FIXTURE['event']);e['units_lost']=1063
        with self.assertRaises(ValueError):SimulatedState(self.sample(),'2027-01-01').apply_inventory_loss(e)

    def test_invalid_loss_keeps_state_available_for_a_valid_event(self):
        original = self.sample()
        state = SimulatedState(original, '2027-01-01')

        for loss in (-1, 0, 1.5, True):
            with self.subTest(loss=loss):
                event = dict(FIXTURE['event'], units_lost=loss)
                with self.assertRaisesRegex(ValueError, 'positive whole number'):
                    state.apply_inventory_loss(event)
                self.assertIs(state.tables['inventory'], original['inventory'])
                self.assertEqual(state.events, [])

        result = state.apply_inventory_loss(FIXTURE['event'])
        self.assertEqual(result['after']['available_quantity'], 100)

    def test_isolation_guard_detects_mutation(self):
        original=self.sample();state=SimulatedState(original,'2027-01-01')
        state.apply_inventory_loss(FIXTURE['event']);original['inventory'].at[0,'available_quantity']=0
        with self.assertRaises(RuntimeError):state.verify_isolation()

    def test_isolation_guard_detects_inventory_type_change(self):
        original = self.sample()
        state = SimulatedState(original, '2027-01-01')
        state.apply_inventory_loss(FIXTURE['event'])
        original['inventory']['available_quantity'] = original['inventory']['available_quantity'].astype('uint64')
        with self.assertRaisesRegex(RuntimeError, 'Frozen inventory changed'):
            state.verify_isolation()

    def test_completed_real_run(self):
        path=ARCHIVED_RUN
        comparison=json.loads((path/'plan_comparison.json').read_text())
        checked('plan',comparison)
        self.assertEqual(comparison['initial_protected_orders'],36)
        self.assertEqual(comparison['revised_protected_orders'],35)
        self.assertEqual(comparison['initial_unresolved_orders'],80)
        self.assertEqual(comparison['revised_unresolved_orders'],81)
        self.assertFalse(comparison['old_plan_reassessment']['valid'])
        self.assertEqual(comparison['conditional_objective_delta_usd'],'11.50')
        self.assertEqual(comparison['removed_selected_transfers'],1)
        manifest=json.loads((path/'run_manifest.json').read_text())
        self.assertTrue(manifest['frozen_source_verified'])
        self.assertFalse(manifest['actions_executed'])
        self.assertEqual(manifest['reference']['status'],'VERIFIED_ARCHIVED_STEP8')

    def test_plan_comparison_detects_a_route_only_change(self):
        summary = json.loads((ARCHIVED_RUN / 'initial_summary.json').read_text())
        initial = {
            'optimization': {
                'plan': summary['plan'],
                'audit': summary['audit'],
                'status': summary['solver_status'],
                'objective_value': summary['conditional_objective_usd'],
            },
            'impact': {'potential_order_ids': summary['impact_potential_order_ids']},
            'financial': {'breakdown': {'total_cost': summary['conditional_financial_exposure_usd']}},
        }
        revised = copy.deepcopy(initial)
        revised['optimization']['plan']['finished_transfers'][0]['route_id'] = 'R0001'

        comparison = compare(initial, revised, {'valid': False})

        self.assertEqual(comparison['removed_selected_transfers'], 1)
        self.assertEqual(comparison['added_selected_transfers'], 1)
        self.assertEqual(comparison['conditional_objective_delta_usd'], '0.00')

    def test_reference_mismatched_assumption_fails(self):
        before=json.loads((ARCHIVED_RUN/'run_manifest.json').read_text())
        fake=dict(before['scenario']);fake['duration_days']=4
        fixture={'status':'RECOMMENDATION_READY','actions_executed':False,'scenario':before['scenario'],
                 'messages':{'optimization':{'data':{'audit':{}}}}}
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'case.json';file.write_text(json.dumps(fixture))
            with self.assertRaises(ValueError):check_reference(file,fake,{'optimization':{'audit':{}}})

    def test_reference_requires_the_archived_plan_to_pass_its_audit(self):
        scenario = FIXTURE['scenario']
        audit = dict(status='FAILED', total_cost_cents=100, orders_protected=0, unresolved_order_ids=['O001'])
        archive = {
            'status': 'RECOMMENDATION_READY', 'actions_executed': False,
            'scenario': scenario, 'case_id': 'archived-example',
            'messages': {'optimization': {'data': {'audit': audit}}},
        }
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'case.json'
            file.write_text(json.dumps(archive), encoding='utf-8')
            baseline = {'optimization': {'audit': dict(audit, status='PASSED')}}
            with self.assertRaisesRegex(ValueError, 'passing independent audit'):
                check_reference(file, scenario, baseline)
            audit['status'] = 'PASSED'
            file.write_text(json.dumps(archive), encoding='utf-8')
            self.assertEqual(check_reference(file, scenario, baseline)['status'], 'VERIFIED_ARCHIVED_STEP8')


if __name__=='__main__':unittest.main()
