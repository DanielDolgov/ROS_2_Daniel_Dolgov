# Copyright 2017 Open Source Robotics Foundation, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Тесты проверки параметров и отказа без пересоздания таймера (ПР04)."""
from geometry_msgs.msg import Twist
from patrol.patrol import (
    choose_command,
    Patrol,
    timer_period_for,
    validate_values,
)
import pytest
import rclpy
from rclpy.parameter import Parameter
from turtlesim.msg import Pose


def _pose():
    pose = Pose()
    pose.x = 5.5
    return pose


def test_no_pose_yields_zero_command():
    """Без позы команда нулевая, даже с ненулевыми параметрами."""
    cmd = choose_command(None, 0.5, 0.3)
    assert isinstance(cmd, Twist)
    assert cmd.linear.x == 0.0
    assert cmd.angular.z == 0.0


def test_pose_yields_parameter_command():
    """Команда берётся из параметров, знак поворота сохраняется."""
    cmd = choose_command(_pose(), 0.8, -0.4)
    assert cmd.linear.x == pytest.approx(0.8)
    assert cmd.angular.z == pytest.approx(-0.4)


def test_normal_change_10_to_5_hz():
    """Обычная смена частоты: набор допустим, период 0,1 -> 0,2 с."""
    assert validate_values(10.0, 0.5, 0.3)[0]
    assert validate_values(5.0, 0.5, 0.3)[0]
    assert timer_period_for(10.0) == pytest.approx(0.1)
    assert timer_period_for(5.0) == pytest.approx(0.2)


def test_rejects_zero():
    """Ноль недопустим: иначе ZeroDivisionError при вычислении периода."""
    ok, reason = validate_values(0.0, 0.5, 0.3)
    assert not ok
    assert 'publish_hz' in reason
    with pytest.raises(ValueError):
        timer_period_for(0.0)


def test_rejects_negative():
    assert not validate_values(-2.0, 0.5, 0.3)[0]


def test_rejects_nan():
    assert not validate_values(float('nan'), 0.5, 0.3)[0]


def test_rejects_infinity_and_out_of_range():
    assert not validate_values(float('inf'), 0.5, 0.3)[0]
    assert not validate_values(30.5, 0.5, 0.3)[0]
    assert not validate_values(0.5, 0.5, 0.3)[0]
    assert not validate_values(10.0, 1.5, 0.3)[0]
    assert not validate_values(10.0, 0.5, 1.5)[0]


def test_range_boundaries_are_inclusive():
    assert validate_values(1.0, 0.0, -1.0)[0]
    assert validate_values(30.0, 1.0, 1.0)[0]


def test_validation_does_not_change_input():
    """Чистая функция не меняет аргументы и не хранит состояние."""
    value = 0.0
    assert not validate_values(value, 0.5, 0.3)[0]
    assert value == 0.0


@pytest.fixture()
def patrol_node():
    """Живой объект ноды без spin: проверка отказа от значения."""
    if not rclpy.ok():
        rclpy.init()
    node = Patrol()
    yield node
    node.destroy_node()


def test_zero_hz_rejected_without_touching_timer(patrol_node):
    """Отклонённый ноль: параметр и таймер остались прежними."""
    old_timer = patrol_node.timer
    result = patrol_node.set_parameters_atomically(
        [Parameter('publish_hz', value=0.0)])
    assert not result.successful
    assert patrol_node.timer is old_timer
    assert patrol_node.publish_hz == pytest.approx(10.0)
    assert patrol_node.timer.is_canceled() is False


def test_valid_hz_recreates_single_timer(patrol_node):
    """Допустимое значение: прежний таймер заменён, нового не два."""
    old_timer = patrol_node.timer
    result = patrol_node.set_parameters_atomically(
        [Parameter('publish_hz', value=5.0)])
    assert result.successful
    assert patrol_node.timer is not old_timer
    assert patrol_node.publish_hz == pytest.approx(5.0)
    assert patrol_node.timer.is_canceled() is False
