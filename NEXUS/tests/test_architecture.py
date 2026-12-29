import unittest
from NEXUS.core.event_bus import EventBus
from NEXUS.core.task_router import TaskRouter
from NEXUS.agent.permissions import PermissionDenied, PermissionManager
class ArchitectureTests(unittest.TestCase):
    def test_event_bus(self):
        bus=EventBus(); seen=[]; bus.subscribe("ready",seen.append); bus.publish("ready",1); self.assertEqual(seen,[1])
    def test_task_router(self):
        self.assertEqual(TaskRouter().classify("Напиши маме").quality,"fast")
        self.assertEqual(TaskRouter().classify("Сделай презентацию").quality,"quality")
    def test_permission_gate(self):
        with self.assertRaises(PermissionDenied): PermissionManager().require("mouse.click")
if __name__=="__main__": unittest.main()
