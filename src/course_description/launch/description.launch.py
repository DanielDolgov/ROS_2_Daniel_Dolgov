# Copyright 2026 daniel_dolgov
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

"""Запуск robot_state_publisher с robot_description из Xacro."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    """Развернуть Xacro в URDF и подать его в robot_state_publisher."""
    pkg_share = get_package_share_directory('course_description')
    xacro_file = os.path.join(pkg_share, 'urdf', 'vehicle.urdf.xacro')

    # robot_description - строка с развёрнутым URDF: xacro выполняется при
    # запуске, поэтому Command + ParameterValue(value_type=str).
    robot_description = ParameterValue(
        Command([FindExecutable(name='xacro'), ' ', xacro_file]),
        value_type=str)

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_rviz', default_value='false',
            description='true - запустить rviz2 с config/display.rviz'),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description}]),

        Node(
            package='rviz2', executable='rviz2', name='rviz2', output='screen',
            condition=IfCondition(LaunchConfiguration('use_rviz')),
            arguments=['-d', os.path.join(pkg_share, 'config', 'display.rviz')]),
    ])
