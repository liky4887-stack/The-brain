"""Adapter tests on a tiny hand-made table set (no xlsx, no network)."""
import copy
from datetime import datetime, timedelta
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "benchmarks"))
import tablets_adapter as ta  # noqa: E402

S = datetime(2018, 2, 5)


def tables():
    c = lambda **k: {"probleminstanceid": "MODEL001", **k}  # noqa: E731
    return {
        "ProblemInstance": [c(planningbuckets="1 WEEK", planningstartdate=S, productionstages=1)],
        "Capacity": [c(machineid="M1", validitydateto=S + timedelta(days=13), validitydatefrom=S, capacity=20)],
        "Material": [c(materialid="A"), c(materialid="B")],
        "BOMHeader": [c(materialid="A", machineid="M1", productiontime=0.01, lotsizemin=1),
                      c(materialid="B", machineid="M1", productiontime=0.02, lotsizemin=1)],
        "SetupMatrix": [c(machineid="M1", materialidfrom=a, materialidto=b, setuptime=0.1, setupcost=5.0)
                        for a in "AB" for b in "AB"],
        "Demand": [c(simulationinstanceid="S", materialid="A", deliverydate=S + timedelta(days=3), quantity=100),
                   c(simulationinstanceid="S", materialid="B", deliverydate=S + timedelta(days=8), quantity=0),
                   c(simulationinstanceid="S", materialid="B", deliverydate=S + timedelta(days=9), quantity=50),
                   c(simulationinstanceid="S", materialid="B", deliverydate=S + timedelta(days=40), quantity=50)],
    }


def test_maps_and_counts():
    f, info = ta.build(tables(), "MODEL001")
    assert info["periods"] == 2 and info["dropped"] == {"zero": 1, "outside": 1}
    assert info["cap_min_per_period"] == pytest.approx(10 * 1440)
    assert len(f.demands) == 2 and f.demands[0].due == S + timedelta(days=1)
    op = {o.item: o for o in f.operations}["A"]
    assert op.duration_per == timedelta(minutes=14.4)


def test_missing_setup_pair_rejected():
    t = tables()
    t["SetupMatrix"] = [r for r in t["SetupMatrix"] if not (r["materialidfrom"] == "A" and r["materialidto"] == "B")]
    with pytest.raises(ta.MappingError):
        ta.build(t, "MODEL001")


@pytest.mark.parametrize("sheet,field", [("BOMHeader", "productiontime"), ("Demand", "quantity"),
                                          ("Capacity", "capacity")])
def test_missing_field_rejected(sheet, field):
    t = copy.deepcopy(tables())
    t[sheet][0][field] = None
    with pytest.raises(ta.MappingError):
        ta.build(t, "MODEL001")


def test_negative_demand_and_multilevel_rejected():
    t = tables()
    t["Demand"][0]["quantity"] = -1
    with pytest.raises(ta.MappingError):
        ta.build(t, "MODEL001")
    with pytest.raises(ta.MappingError):
        ta.build(tables(), "SET1")
