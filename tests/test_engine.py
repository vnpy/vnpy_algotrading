from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from unittest.mock import Mock

from vnpy.event import Event, EventEngine
from vnpy.trader.constant import Direction, Exchange, Offset
from vnpy.trader.engine import MainEngine
from vnpy.trader.event import EVENT_TICK
from vnpy.trader.object import TickData

from vnpy_algotrading.engine import AlgoEngine
from vnpy_algotrading.template import AlgoTemplate


def test_tick_callback_can_finish_and_add_algorithms() -> None:
    engine = AlgoEngine(Mock(spec=MainEngine), EventEngine())
    tick = TickData(gateway_name="FAKE", symbol="ag2506", exchange=Exchange.SHFE, datetime=datetime(2025, 1, 2))
    event = Event(EVENT_TICK, tick)
    algos = engine.symbol_algo_map[tick.vt_symbol]
    received: list[str] = []

    class RecordingAlgo(AlgoTemplate):
        def on_tick(self, tick: TickData) -> None:
            if self.algo_name == "first":
                self.finish()
                # 在分发结束前从另一线程启动算法，避免依赖线程调度时机。
                with ThreadPoolExecutor(max_workers=1) as executor:
                    executor.submit(start, "new").result()
                    executor.submit(start, "another").result()
            else:
                received.append(self.algo_name)

    def start(name: str) -> None:
        algo = RecordingAlgo(engine, name, tick.vt_symbol, Direction.LONG, Offset.OPEN, 10, 1, {})
        engine.algos[name] = algo
        algos.add(algo)
        algo.start()

    start("first")
    start("existing")
    engine.process_tick_event(event)
    assert received == ["existing"]
    assert "first" not in engine.algos

    received.clear()
    engine.process_tick_event(event)
    assert sorted(received) == ["another", "existing", "new"]
