from unittest import TestCase
from uuid import uuid4
from fastapi import HTTPException
from backend.northstar.networking import plan, HEADER


class Networking(TestCase):
    def setUp(self):
        self.event=dict(contact=str(uuid4()),event=str(uuid4()),previous='',
            values=['Clinic','Test','','Lead','Research','','LinkedIn DM','','','No','','','',''])

    def test_history(self):
        first=plan([HEADER],self.event)['row']
        self.assertTrue(plan([HEADER,first],self.event)['saved'])
        edit=dict(self.event,event=str(uuid4()),previous=first[16])
        second=plan([HEADER,first],edit)['row']
        with self.assertRaises(HTTPException):
            plan([HEADER,second,first],dict(edit,event=str(uuid4())))

    def test_permission_and_schema(self):
        with self.assertRaises(HTTPException):
            plan([['unexpected']],None)
        self.event['values'][8]='+919999999999'
        with self.assertRaises(HTTPException):
            plan([HEADER],self.event)
        self.event['values'][9]='Yes'
        self.assertEqual(plan([HEADER],self.event)['row'][8],'+919999999999')
