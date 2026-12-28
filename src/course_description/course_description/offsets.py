"""Ожидаемые преобразования звеньев модели в base_link (ПР06)."""

# Xacro разворачивается той же утилитой, что и в launch, поэтому числа
# совпадают с ros2 run tf2_ros tf2_echo <parent> <child>.

import argparse
import math
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

DEFAULT_FRAMES = ('camera_link', 'camera_optical_frame', 'lidar_link', 'imu_link')


def candidates():
    """Возможные пути к Xacro: установленный пакет и дерево исходников."""
    here = Path(__file__).resolve().parents[1]
    paths = []
    try:
        from ament_index_python.packages import get_package_share_directory
    except ImportError:
        paths.append(here / 'urdf' / 'vehicle.urdf.xacro')
        return paths
    from ament_index_python.packages import PackageNotFoundError
    try:
        share = Path(get_package_share_directory('course_description'))
    except PackageNotFoundError:
        share = here
    paths.append(share / 'urdf' / 'vehicle.urdf.xacro')
    paths.append(here / 'urdf' / 'vehicle.urdf.xacro')
    return paths


def xacro_path():
    """Первый существующий путь к Xacro."""
    for candidate in candidates():
        if candidate.exists():
            return candidate
    raise SystemExit('vehicle.urdf.xacro не найден, искали: %s'
                     % ', '.join(str(c) for c in candidates()))


def expand_urdf():
    """Корень развёрнутого Xacro (Expanded URDF)."""
    text = subprocess.run(['xacro', str(xacro_path())], check=True,
                          capture_output=True, text=True).stdout
    return ET.fromstring(text)


def as_floats(text):
    """Строка "0.28 0 0.38" -> три числа; пустое значение -> нули."""
    if not text:
        return (0.0, 0.0, 0.0)
    return tuple(float(value) for value in text.split())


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
            'xyz': as_floats(origin.get('xyz')) if origin is not None else (0,) * 3,
            'rpy': as_floats(origin.get('rpy')) if origin is not None else (0,) * 3,
            'axis': as_floats(axis.get('xyz')) if axis is not None else (0,) * 3,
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


def chain_of(frame, joints):
    """Цепочка сочленений от base_link до звена."""
    by_child = {spec['child']: spec for spec in joints.values()}
    chain = []
    current = frame
    seen = set()
    while current in by_child:
        if current in seen:
            raise SystemExit('цикл сочленений около %s' % current)
        seen.add(current)
        spec = by_child[current]
        chain.append(spec)
        current = spec['parent']
    return list(reversed(chain))


def absolute_transform(frame, joints):
    """Преобразование звена в base_link по цепочке сочленений."""
    position = (0.0, 0.0, 0.0)
    matrix = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    for spec in chain_of(frame, joints):
        shift = apply_matrix(matrix, spec['xyz'])
        position = tuple(position[i] + shift[i] for i in range(3))
        matrix = multiply(matrix, rotation(spec['rpy']))
    return position


def joint_of_child(child, joints):
    """Сочленение, публикующее звено."""
    for name, spec in joints.items():
        if spec['child'] == child:
            return name, spec
    raise SystemExit('нет звена %s' % child)


def report(frames, joints):
    """Напечатать ожидаемое преобразование каждого звена."""
    for frame in frames:
        name, spec = joint_of_child(frame, joints)
        position = absolute_transform(frame, joints)
        print('%-22s %-10s %-26s x=%.4f y=%.4f z=%.4f'
              % (frame, spec['type'], name, *position))


def show_defect(joints, child, parent):
    """Показать позицию звена до и после смены родителя при том же origin."""
    name, spec = joint_of_child(child, joints)
    before = absolute_transform(child, joints)
    previous = spec['parent']
    spec['parent'] = parent
    after = absolute_transform(child, joints)
    print('%s: parent %s -> %s, origin xyz=%s без изменений'
          % (name, previous, parent,
             ' '.join('%.4f' % v for v in spec['xyz'])))
    print('  было   x=%.4f y=%.4f z=%.4f' % before)
    print('  стало  x=%.4f y=%.4f z=%.4f' % after)


def main():
    """Ожидаемые преобразования; --defect CHILD:PARENT меняет родителя."""
    parser = argparse.ArgumentParser(
        description='Ожидаемые преобразования звеньев в base_link')
    parser.add_argument('frames', nargs='*', default=list(DEFAULT_FRAMES),
                        help='имена звеньев (по умолчанию фиксированные сенсоры)')
    parser.add_argument('--defect', metavar='CHILD:PARENT',
                        help='переставить родителя и показать оба результата')
    args = parser.parse_args()

    joints = joints_of(expand_urdf())
    report(args.frames or list(DEFAULT_FRAMES), joints)
    if args.defect:
        child, parent = args.defect.split(':')
        show_defect(joints, child, parent)


if __name__ == '__main__':
    main()
