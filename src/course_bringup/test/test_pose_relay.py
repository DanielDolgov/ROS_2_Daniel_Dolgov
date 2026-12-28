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

"""Тесты профиля QoS для pose_relay (ПР05)."""

from course_bringup import pose_relay
import pytest
from rclpy.qos import QoSDurabilityPolicy, QoSReliabilityPolicy


def test_sensor_topic_is_relative():
    """Префикс имени сенсора добавляет namespace из launch."""
    assert not pose_relay.SENSOR_TOPIC.startswith('/')
    assert pose_relay.POSE_TOPIC.startswith('/')


def test_reliability_names_are_normalized():
    assert pose_relay.reliability_policy_for('best_effort') is QoSReliabilityPolicy.BEST_EFFORT
    assert pose_relay.reliability_policy_for('BEST-EFFORT') is QoSReliabilityPolicy.BEST_EFFORT
    assert pose_relay.reliability_policy_for(' reliable ') is QoSReliabilityPolicy.RELIABLE


def test_make_qos_keeps_depth_and_durability():
    qos = pose_relay.make_qos('best_effort', depth=10)
    assert qos.reliability is QoSReliabilityPolicy.BEST_EFFORT
    assert qos.depth == 10
    assert qos.durability is QoSDurabilityPolicy.VOLATILE
    assert pose_relay.make_qos('reliable').reliability is QoSReliabilityPolicy.RELIABLE


def test_unknown_profile_rejected():
    with pytest.raises(ValueError):
        pose_relay.reliability_policy_for('reliable-ish')
    with pytest.raises(ValueError):
        pose_relay.make_qos('')
