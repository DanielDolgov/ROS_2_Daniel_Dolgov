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

"""Структура и геометрия модели course_ackermann (ПР06)."""

import math
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

PACKAGE_DIR = Path(__file__).resolve().parents[1]
XACRO_FILE = PACKAGE_DIR / 'urdf' / 'vehicle.urdf.xacro'

STEER_PREFIXES = ('front_left', 'front_right')
WHEEL_PREFIXES = ('front_left', 'front_right', 'rear_left', 'rear_right')

# camera_optical_frame - чистый фрейм REP-103, геометрии и массы нет
FRAME_ONLY = {'camera_optical_frame'}
EXPECTED_LINKS = (
    {'base_link', 'camera_link', 'lidar_link', 'imu_link'}
    | {'%s_steering_link' % p for p in STEER_PREFIXES}
    | {'%s_wheel_link' % p for p in WHEEL_PREFIXES}
    | FRAME_ONLY
)


def xacro_properties():
    """Именованные параметры Xacro с вычисленными значениями."""
    root = ET.parse(XACRO_FILE).getroot()
    env = {'pi': math.pi}
    for node in root:
        if not node.tag.endswith('}property'):
            continue
        raw = node.get('value').strip()
        if raw.startswith('${'):
            env[node.get('name')] = eval(raw[2:-1], {}, dict(env))
        else:
            env[node.get('name')] = float(raw)
    return env


def floats(text):
    """Строка "1 2 3" -> три числа."""
    return tuple(float(part) for part in text.split())


def joints_of(root):
    """Имя сочленения -> тип, родитель, потомок, origin и ось."""
    result = {}
    for joint in root.findall('joint'):
        origin = joint.find('origin')
        axis = joint.find('axis')
        result[joint.get('name')] = {
            'type': joint.get('type'),
            'parent': joint.find('parent').get('link'),
            'child': joint.find('child').get('link'),
            'xyz': floats(origin.get('xyz')) if origin is not None else (0,) * 3,
            'rpy': floats(origin.get('rpy')) if origin is not None else (0,) * 3,
            'axis': floats(axis.get('xyz')) if axis is not None else (0,) * 3,
        }
    return result


def rotation(rpy):
    """Матрица поворота URDF: R = Rz(yaw) Ry(pitch) Rx(roll)."""
    roll, pitch, yaw = rpy
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return (
        (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
        (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
        (-sp, cp * sr, cp * cr),
    )


def multiply(left, right):
    """Произведение двух матриц поворота."""
    return tuple(
        tuple(sum(left[row][k] * right[k][col] for k in range(3))
              for col in range(3)) for row in range(3))


def apply_matrix(matrix, vector):
    """Умножение матрицы поворота на вектор."""
    return tuple(
        sum(matrix[row][k] * vector[k] for k in range(3)) for row in range(3))


def absolute_transform(frame, joints):
    """Преобразование звена в base_link, пересчитанное независимо от Xacro."""
    by_child = {spec['child']: spec for spec in joints.values()}
    chain = []
    current = frame
    while current in by_child:
        spec = by_child[current]
        chain.append(spec)
        current = spec['parent']
    position = (0.0, 0.0, 0.0)
    matrix = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    for spec in reversed(chain):
        shift = apply_matrix(matrix, spec['xyz'])
        position = tuple(position[i] + shift[i] for i in range(3))
        matrix = multiply(matrix, rotation(spec['rpy']))
    return position


def close(actual, expected, tol=1e-6):
    """Сравнение двух троек чисел с допуском."""
    return all(abs(a - e) <= tol for a, e in zip(actual, expected))


@pytest.fixture(scope='module')
def urdf():
    """Развёрнутый URDF одного модуля целиком."""
    if shutil.which('xacro') is None:
        pytest.skip('утилита xacro не установлена')
    text = subprocess.run(['xacro', str(XACRO_FILE)], check=True,
                          capture_output=True, text=True).stdout
    return ET.fromstring(text)


def test_tree_is_connected_and_acyclic(urdf):
    """Один корень, у звена ровно один родитель, всё достижимо из него."""
    links = {link.get('name') for link in urdf.findall('link')}
    assert links == EXPECTED_LINKS
    joints = joints_of(urdf)
    children = [spec['child'] for spec in joints.values()]
    assert len(children) == len(set(children)), 'звено имеет двух родителей'
    assert links - set(children) == {'base_link'}
    reachable = {'base_link'}
    while True:
        found = {spec['child'] for spec in joints.values()
                 if spec['parent'] in reachable and spec['child'] not in reachable}
        assert found or reachable == links, 'дерево не связно или содержит цикл'
        if not found:
            break
        reachable |= found


def test_sensor_parents_match_contract(urdf):
    """Сенсоры закреплены на корпусе - этот тест падает на дефекте."""
    joints = joints_of(urdf)
    assert joints['lidar_link_joint']['parent'] == 'base_link'
    assert joints['camera_link_joint']['parent'] == 'base_link'
    assert joints['imu_link_joint']['parent'] == 'base_link'
    assert joints['camera_optical_joint']['parent'] == 'camera_link'


def test_sensor_joints_are_fixed(urdf):
    """Позиции сенсоров неизменны: только fixed-сочленения."""
    joints = joints_of(urdf)
    for name in ('lidar_link_joint', 'camera_link_joint', 'imu_link_joint',
                 'camera_optical_joint'):
        assert joints[name]['type'] == 'fixed'


def test_sensor_absolute_positions(urdf):
    """Абсолютные позиции сенсоров пересчитаны независимо от Xacro."""
    joints = joints_of(urdf)
    p = xacro_properties()
    assert close(absolute_transform('lidar_link', joints),
                 (p['lidar_x'], 0.0, p['lidar_z']))
    assert close(absolute_transform('camera_link', joints),
                 (p['camera_x'], 0.0, p['camera_z']))
    assert close(absolute_transform('imu_link', joints),
                 (p['imu_x'], 0.0, p['imu_z']))


def test_camera_points_forward(urdf):
    """Камера смещена вперёд по x (REP-103) и не смещена по y."""
    x, y, _ = joints_of(urdf)['camera_link_joint']['xyz']
    assert x > 0
    assert y == 0.0


def test_camera_optical_frame_rotation(urdf):
    """Оптическая ось камеры: rpy = (-pi/2, 0, -pi/2), без смещения."""
    joint = joints_of(urdf)['camera_optical_joint']
    assert close(joint['xyz'], (0.0, 0.0, 0.0))
    assert close(joint['rpy'], (-math.pi / 2, 0.0, -math.pi / 2))


def test_wheels_touch_ground_and_match_track(urdf):
    """Центр колеса на высоте радиуса, оси по колее, передние вперёд по x."""
    joints = joints_of(urdf)
    p = xacro_properties()
    half_track = p['track_width'] / 2 + p['wheel_width'] / 2
    expected = {
        'front_left': (p['wheelbase'] / 2, half_track),
        'front_right': (p['wheelbase'] / 2, -half_track),
        'rear_left': (-p['wheelbase'] / 2, half_track),
        'rear_right': (-p['wheelbase'] / 2, -half_track),
    }
    for prefix, (x, y) in expected.items():
        position = absolute_transform('%s_wheel_link' % prefix, joints)
        assert close(position, (x, y, p['wheel_radius'])), (prefix, position)
        joint = joints['%s_wheel_joint' % prefix]
        assert joint['type'] == 'continuous'
        assert joint['axis'] == (0.0, 1.0, 0.0)


def test_steering_is_revolute_about_z(urdf):
    """Ackermann: передние колёса поворачиваются вокруг z с ограничением."""
    joints = joints_of(urdf)
    for prefix in STEER_PREFIXES:
        joint = joints['%s_steering_joint' % prefix]
        assert joint['type'] == 'revolute'
        assert joint['axis'] == (0.0, 0.0, 1.0)
        assert joint['child'] == '%s_steering_link' % prefix


def test_links_have_visual_collision_inertial(urdf):
    """У звена есть visual, collision и inertial с положительной массой."""
    for link in urdf.findall('link'):
        name = link.get('name')
        if name in FRAME_ONLY:
            continue
        assert link.find('visual') is not None, '%s: нет visual' % name
        assert link.find('collision') is not None, '%s: нет collision' % name
        inertial = link.find('inertial')
        assert inertial is not None, '%s: нет inertial' % name
        mass = inertial.find('mass')
        assert mass is not None, '%s: нет mass' % name
        assert float(mass.get('value')) > 0.0, '%s: масса <= 0' % name


def test_inertia_is_physically_possible(urdf):
    """Главные моменты положительны и выполняют неравенство треугольника."""
    eps = 1e-9
    tensors = urdf.findall('link/inertial/inertia')
    assert len(tensors) == len(EXPECTED_LINKS) - len(FRAME_ONLY)
    for tensor in tensors:
        ixx = float(tensor.get('ixx'))
        iyy = float(tensor.get('iyy'))
        izz = float(tensor.get('izz'))
        assert ixx > eps and iyy > eps and izz > eps
        assert ixx + iyy >= izz - eps
        assert ixx + izz >= iyy - eps
        assert iyy + izz >= ixx - eps


def test_wheel_inertia_matches_cylinder(urdf):
    """Момент колеса вокруг оси вращения = m r^2 / 2: числа согласованы."""
    p = xacro_properties()
    expected = p['wheel_mass'] * p['wheel_radius'] ** 2 / 2
    for link in urdf.findall('link'):
        if not link.get('name').endswith('_wheel_link'):
            continue
        tensor = link.find('inertial').find('inertia')
        assert abs(float(tensor.get('izz')) - expected) < 1e-9


def test_dimensions_are_parameterized():
    """В геометрии макросов размеры только из xacro:property, без литералов."""
    text = XACRO_FILE.read_text(encoding='utf-8')
    for block in text.split('<xacro:macro')[1:]:
        body = block.split('</xacro:macro>')[0]
        for geometry in body.split('<geometry>')[1:]:
            chunk = geometry.split('</geometry>')[0]
            assert '.' not in chunk, 'литерал в геометрии макроса: %r' % chunk


def test_required_properties_defined():
    """База, колея и радиус колеса вынесены в именованные параметры."""
    p = xacro_properties()
    for name in ('wheelbase', 'track_width', 'wheel_radius', 'wheel_width'):
        assert p[name] > 0.0, 'свойство %s отсутствует или <= 0' % name
    assert p['chassis_length'] > p['wheelbase']
    assert p['chassis_width'] > p['track_width']
