import os
import xacro
from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # -------------------------------------------------------------------
    # Package Paths
    # -------------------------------------------------------------------
    bringup_pkg = get_package_share_directory('my_robot_bringup')
    description_pkg = get_package_share_directory('my_robot_description')
    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')

    # Config File Paths
    xacro_file = os.path.join(description_pkg, 'urdf', 'robot.urdf.xacro')
    ekf_config = os.path.join(bringup_pkg, 'config', 'ekf.yaml')

    # Parse Xacro file into raw URDF XML string
    robot_description_xml = xacro.process_file(xacro_file).toxml()

    # -------------------------------------------------------------------
    # Launch Arguments
    # -------------------------------------------------------------------
    use_sim_time = LaunchConfiguration('use_sim_time', default='true')

    # -------------------------------------------------------------------
    # 1. Robot State Publisher Node
    # -------------------------------------------------------------------
    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_xml,
            'use_sim_time': use_sim_time
        }]
    )

    # -------------------------------------------------------------------
    # 2. Gazebo Simulation Environment
    # -------------------------------------------------------------------
    gazebo_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': '-r empty.sdf'}.items()
    )

    # Spawner Node: Instantiates the robot into Gazebo from /robot_description
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', 'diffbot',
            '-z', '0.1'
        ],
        output='screen'
    )

    # -------------------------------------------------------------------
    # 3. ROS-Gazebo Bridge (ros_gz_bridge)
    # Direction key:
    #   '[' = Gazebo to ROS 2
    #   ']' = ROS 2 to Gazebo
    # -------------------------------------------------------------------
    ros_gz_bridge_node = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            # Clock Sync
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            # Velocity Commands
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            # Wheel Odometry Output
            '/odom_raw@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            # IMU Sensor Output
            '/imu/data@sensor_msgs/msg/Imu[gz.msgs.IMU',
            # Joint States
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
        ],
        parameters=[{'use_sim_time': use_sim_time}],
        output='screen'
    )

    # -------------------------------------------------------------------
    # 4. Extended Kalman Filter (EKF) Node
    # -------------------------------------------------------------------
    ekf_node = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[
            ekf_config,
            {'use_sim_time': use_sim_time}
        ]
    )

    # -------------------------------------------------------------------
    # Return Launch Description
    # -------------------------------------------------------------------
    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use simulation (Gazebo) clock if true'
        ),
        robot_state_publisher_node,
        gazebo_sim,
        spawn_robot,
        ros_gz_bridge_node,
        ekf_node,
    ])