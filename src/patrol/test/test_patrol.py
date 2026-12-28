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

"""Тесты чистой функции выбора команды (ПР03, п. 4)."""
from geometry_msgs.msg import Twist
from patrol.patrol import choose_command
from turtlesim.msg import Pose


def test_no_pose_yields_zero_command():
    """Без позы команда нулевая."""
    cmd = choose_command(None)
    assert isinstance(cmd, Twist)
    assert cmd.linear.x == 0.0
    assert cmd.angular.z == 0.0


def test_pose_yields_patrol_command():
    """Есть поза -> скорость 0.5 и поворот 0.3."""
    pose = Pose()
    pose.x = 5.5
    cmd = choose_command(pose)
    assert cmd.linear.x == 0.5
    assert cmd.angular.z == 0.3


def test_choose_command_is_pure():
    """Функция не хранит состояние между вызовами."""
    pose = Pose()
    cmd = choose_command(pose)
    cmd.linear.x = 9.9
    assert choose_command(pose).linear.x == 0.5
