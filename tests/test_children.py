"""Child invocation paging, conservative observations and SQL ownership contracts."""

from copy import deepcopy
import unittest

from dashboard.timestamps import Timestamp, TICKS_PER_SECOND, parse_timestamp
from tests.detail_sections import DetailSectionTests, NOW


def observation(identifier=1, **changes):
    start = Timestamp(NOW.utc_ticks - 60*TICKS_PER_SECOND + identifier%5)
    return {'page_empty':0,'observation_id':identifier,'execution_id':42,
            'package_name':'Probe.dtsx','package_path':r'\Package','execution_path':r'\Probe\Task[1]',
            'source_name':'Task','started_at':start,'ended_at':Timestamp(start.utc_ticks+1),
            'source_type':30,**changes}


class ChildTests(DetailSectionTests, unittest.TestCase):
    route, schema = 'children', 'ChildrenResponse'
    id_field, time_field, flag = 'observation_id', 'started_at', 'has_unidentified_starts'
    default_parameters = (42,51,251,None,None,1,0)
    other_resources = ('v1/executions','v1/folders','v1/executables')
    invalid_extra = {'q':'private-canary'}
    malformed = ({'observation_id':True},{'execution_id':43},{'source_type':True},{'source_type':32768},
                        {'source_name':'x'*4001},{'source_name':'😀'*2001},{'package_name':''},
                        {'package_path':None},{'package_path':r'\Package\Task'},{'execution_path':None},
                        {'execution_path':'x'*16385},{'execution_path':r'\Root'},{'source_name':'\ud800'},
                        {'started_at':None},{'ended_at':Timestamp(NOW.utc_ticks-100*TICKS_PER_SECOND)},
                        {'page_empty':2},{'has_unidentified_starts':None})
    row = staticmethod(observation)

    def initial_rows(self):
        return [observation(i,ended_at=None if i%7==0 else observation(i)['ended_at']) for i in range(1,252)]

    def query_fixture(self,resource,parameters,**settings):
        identifier = parameters[0]
        source = [r for r in self.rows if r['execution_id']==identifier]
        if resource=='api-children-fence.sql':
            return {'upper_id':max((r['observation_id'] for r in source),default=None),'has_unidentified_starts':self.unidentified}
        _,take,upper,last,last_time,by_time,descending = parameters
        candidates,compare = self.ordered([r for r in source if r['observation_id']<=upper],by_time,descending)
        if last is not None:
            boundary = {'observation_id':last,'started_at':parse_timestamp(last_time) if last_time else None}
            candidates = [r for r in candidates if compare(r,boundary)>0]
        return [{**r,'has_unidentified_starts':self.unidentified} for r in deepcopy(candidates[:take])] or [{'execution_id':identifier,'observation_id':None,'page_empty':1,'has_unidentified_starts':self.unidentified}]

    def test_incomplete_states_nullable_source_and_exact_duration(self):
        self.rows = [observation(),observation(2,package_name=None,source_name=None,source_type=None,ended_at=None)]
        rows = self.page()['data']
        by_id = {r['observation_id']:r for r in rows}
        self.assertEqual((by_id['1']['state'],by_id['1']['duration_seconds']),('complete',0.0000001))
        self.assertEqual(by_id['2']['state'],'incomplete')
        self.assertTrue(all(by_id['2'][k] is None for k in ('package_name','source_name','source_type','ended_at','duration_seconds')))
        self.assertTrue(all(r['execution_id']=='42' for r in rows))

    def test_wide_unicode_paths_names_and_bigint_ids_remain_exact(self):
        identifier = 9223372036854775807
        path = '\\P\\'+'😀'*16380
        self.rows = [observation(identifier,execution_id=9007199254740993,package_name='😀'*130,
                                 execution_path=path,source_name='😀'*2000,source_type=-32768)]
        row = self.page(identifier='9007199254740993')['data'][0]
        self.assertEqual(row['observation_id'],str(identifier))
        self.assertEqual(row['execution_path'],path)
        self.assertEqual(row['execution_id'],'9007199254740993')
        self.assertEqual(row['source_type'],-32768)

    def test_unidentified_starts_are_explicit_and_never_labelled_not_recorded(self):
        self.unidentified = True
        for rows in ([],[observation()]):
            for level in (None,{'code':0,'name':'none'},{'code':1,'name':'basic'}):
                self.rows = rows
                self.visible.return_value = {'logging_level':level}
                page = self.page()
                self.assertTrue(page['meta']['has_unidentified_starts'])
                self.assertEqual(page['meta']['availability'],'unknown')
                self.assertEqual(len(page['data']),len(rows))

    def test_extra_private_fields_are_never_returned_or_logged(self):
        self.rows = [observation(execution_value='private-value-canary',message='private-message-canary',
                                 message_source_id='private-source-canary')]
        with self.assertLogs(self.app.logger,level='INFO') as logged:
            page = self.page()
        self.assertNotIn('private-',str(page)+'\n'.join(logged.output))
