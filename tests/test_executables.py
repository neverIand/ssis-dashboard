"""Scoped executable paging, nullable observations and query ownership contracts."""

from copy import deepcopy
import json
import unittest

from dashboard.timestamps import Timestamp, TICKS_PER_SECOND, parse_timestamp
from tests.detail_sections import DetailSectionTests, NOW


def observation(identifier=1, **changes):
    start = Timestamp(NOW.utc_ticks - 60*TICKS_PER_SECOND + identifier%5)
    return {'page_empty':0,'statistics_id':identifier,'execution_id':42,'executable_id':identifier%7+1,
            'package_name':'Probe.dtsx','package_path':r'\Package\Task','execution_path':r'\Probe\Task[1]',
            'name':'Task','started_at':start,'ended_at':Timestamp(start.utc_ticks+1),
            'execution_result':0,**changes}


class ExecutableTests(DetailSectionTests, unittest.TestCase):
    route, schema = 'executables', 'ExecutablesResponse'
    id_field, time_field = 'statistics_id', 'started_at'
    default_parameters = (42,51,251,None,None,None,1,0)
    other_resources = ('v1/executions','v1/folders','v1/children')
    invalid_extra = {'q':'private-canary'}
    malformed = ({'statistics_id':True},{'executable_id':0},{'execution_id':43},{'execution_result':True},
                        {'execution_result':32768},{'name':'x'*4001},{'name':'😀'*2001},{'package_name':''},
                        {'package_path':'x'*16385},{'execution_path':'😀'*16385},{'name':'\ud800'},{'page_empty':2})
    row = staticmethod(observation)

    def initial_rows(self):
        return [observation(i,started_at=None if i%11==0 else observation(i)['started_at'],
                                 ended_at=None if i%11==0 or i%7==0 else observation(i)['ended_at'],
                                 execution_result=None if i%7==0 else (32767 if i==5 else i%4)) for i in range(1,252)]

    def query_fixture(self,resource,parameters,**settings):
        identifier = parameters[0]
        source = [r for r in self.rows if r['execution_id']==identifier]
        if resource=='api-executables-fence.sql':
            return {'upper_id':max((r['statistics_id'] for r in source),default=None)}
        _,take,upper,last,last_time,last_null,by_time,descending = parameters
        candidates,compare = self.ordered([r for r in source if r['statistics_id']<=upper],by_time,descending)
        if last is not None:
            boundary = {'statistics_id':last,'started_at':None if last_null else parse_timestamp(last_time) if last_time else None}
            candidates = [r for r in candidates if compare(r,boundary)>0]
        return deepcopy(candidates[:take]) or [{'execution_id':identifier,'statistics_id':None,'page_empty':1}]

    def test_nullable_observations_unknown_result_codes_and_exact_duration(self):
        for result,name in ((0,'success'),(1,'failure'),(2,'completion'),(3,'cancelled'),(-32768,'unknown'),(32767,'unknown')):
            self.rows = [observation(execution_result=result)]
            row = self.page()['data'][0]
            self.assertEqual(row['result'],{'code':result,'name':name})
            self.assertEqual(row['duration_seconds'],0.0000001)
        self.rows = [observation(package_name=None,package_path=None,execution_path=None,name=None,
                                 started_at=None,ended_at=None,execution_result=None)]
        row = self.page()['data'][0]
        self.assertTrue(all(row[k] is None for k in ('package_name','package_path','execution_path','name','started_at',
                         'ended_at','duration_seconds','result')))

    def test_an_end_before_its_start_keeps_the_row_with_a_null_duration_and_one_warning(self):
        start = Timestamp(NOW.utc_ticks-60*TICKS_PER_SECOND)
        self.rows = [observation(1,started_at=start,ended_at=Timestamp(start.utc_ticks-1)),
                     observation(2,started_at=start,ended_at=Timestamp(start.utc_ticks-100*TICKS_PER_SECOND)),
                     observation(3)]
        with self.assertLogs(self.app.logger,level='WARNING') as logged:
            rows = {row['statistics_id']:row for row in self.page()['data']}
        self.assertEqual([rows[key]['duration_seconds'] for key in '123'],[None,None,0.0000001])
        self.assertTrue(all(rows[key]['ended_at'] < rows[key]['started_at'] for key in '12'))
        record, = [json.loads(item.getMessage()) for item in logged.records]
        self.assertEqual((record['event'],record['status'],record['reversed_timings'],logged.records[0].levelname),
                         ('request_completed',200,2,'WARNING'))

    def test_wide_unicode_paths_names_and_bigint_ids_remain_exact(self):
        identifier = 9223372036854775807
        self.rows = [observation(identifier,execution_id=9007199254740993,executable_id=identifier,
                                 package_name='😀'*130,package_path='😀'*16384,execution_path='x'*16384,name='😀'*2000)]
        row = self.page(identifier='9007199254740993')['data'][0]
        self.assertEqual(row['statistics_id'],str(identifier))
        self.assertEqual(row['executable_id'],str(identifier))
        self.assertEqual(row['package_path'],'😀'*16384)
        self.assertEqual(row['execution_id'],'9007199254740993')

    def test_null_start_segment_can_continue_in_both_directions(self):
        self.rows = [observation(1,started_at=None,ended_at=None),observation(2,started_at=None,ended_at=None),
                     observation(3),observation(4)]
        for direction in ('asc','desc'):
            values = {'limit':'1','direction':direction}
            page = self.page(values)
            result = list(page['data'])
            saw_null_key = False
            while page['meta']['has_more']:
                saw_null_key |= self.payload(page)['sort_nulls']==[True]
                page = self.page({**values,'cursor':page['meta']['next_cursor']})
                result += page['data']
            expected,_ = self.ordered(self.rows,True,direction=='desc')
            self.assertEqual([r['statistics_id'] for r in result],[str(r['statistics_id']) for r in expected])
            self.assertTrue(saw_null_key)

    def test_extra_private_fields_are_never_returned_or_logged(self):
        self.rows = [observation(execution_value='private-value-canary',message='private-message-canary')]
        with self.assertLogs(self.app.logger,level='INFO') as logged:
            page = self.page()
        self.assertNotIn('private-',str(page)+'\n'.join(logged.output))
