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

"""Запуск patrol, turtlesim, pose_relay, монитора и recorder одной командой."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description():
    """Аргументы, namespace, переназначения, логи и запись MCAP."""
    namespace = LaunchConfiguration('namespace')
    # Имя топика собирается при запуске: на этапе описания namespace не известен.
    sensor_topic = PythonExpression(["'/' + '", namespace, "' + '/sensor_pose'"])

    return LaunchDescription([
        DeclareLaunchArgument(
            'namespace', default_value='robot_a',
            description='Пространство имён изолированной системы'),
        DeclareLaunchArgument(
            'record', default_value='false',
            description='true - запустить ros2 bag record (через IfCondition)'),
        DeclareLaunchArgument(
            'bag_dir', default_value='evidence/pr05/bag',
            description='Каталог записи MCAP'),
        DeclareLaunchArgument(
            'subscriber_reliability', default_value='reliable',
            description='Профиль подписчика: reliable|best_effort'),

        # Симулятор один и глобально: черепашка общая, не на namespace.
        Node(
            package='turtlesim', executable='turtlesim_node',
            name='turtlesim', output='screen'),

        # patrol в namespace; относительный cmd_vel переназначен в глобальный.
        Node(
            package='patrol', executable='patrol', name='patrol',
            namespace=namespace,
            remappings=[('cmd_vel', '/turtle1/cmd_vel')],
            output='screen'),

        Node(
            package='course_bringup', executable='pose_relay',
            name='pose_relay', namespace=namespace, output='screen'),

        Node(
            package='course_bringup', executable='pose_monitor',
            name='pose_monitor', namespace=namespace,
            parameters=[{
                'reliability': LaunchConfiguration('subscriber_reliability'),
            }],
            output='screen'),

        # LaunchConfiguration нельзя проверять обычным if: на этапе описания
        # запуска значение ещё не подставлено - решает IfCondition.
        ExecuteProcess(
            cmd=['ros2', 'bag', 'record', '-s', 'mcap',
                 '-o', LaunchConfiguration('bag_dir'),
                 '--topics', sensor_topic],
            output='screen',
            condition=IfCondition(LaunchConfiguration('record'))),
    ])
