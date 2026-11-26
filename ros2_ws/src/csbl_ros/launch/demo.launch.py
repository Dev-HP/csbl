"""Demo completa: simulação + estimador CSBL + avaliador + RViz.

ros2 launch csbl_ros demo.launch.py [seed:=43] [fator_tempo:=1.0] [duracao_s:=120.0] [rviz:=true] [rosbridge:=true]
                                    [mapa_dir:=/caminho/mapa] [qhat_arquivo:=/caminho/qhat.json]
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory("csbl_ros")
    params = os.path.join(share, "config", "params.yaml")
    rviz_cfg = os.path.join(share, "rviz", "csbl.rviz")
    lc = LaunchConfiguration
    args = [
        DeclareLaunchArgument("seed", default_value="43"),
        DeclareLaunchArgument("fator_tempo", default_value="1.0"),
        DeclareLaunchArgument("duracao_s", default_value="120.0"),   # mesma duração dos resultados
        DeclareLaunchArgument("rviz", default_value="true"),
        DeclareLaunchArgument("mapa_dir", default_value=os.path.join(share, "mapas", "sintetico")),
        DeclareLaunchArgument("qhat_arquivo", default_value=os.path.join(share, "config", "qhat_sintetico.json")),
        DeclareLaunchArgument("saida_dir", default_value=os.path.join(os.getcwd(), "resultados_ros")),
        DeclareLaunchArgument("rosbridge", default_value="false", description="WebSocket para a Estação web (aba Ao vivo)"),
        DeclareLaunchArgument("n_reloc", default_value="1", description="salvaguarda (1 = publicado, 3 = recomendado)"),
        DeclareLaunchArgument("raio_max_rastreio", default_value="0.0", description="salvaguarda (0 = sem limite, 180 = recomendado)"),
    ]
    sim = Node(package="csbl_ros", executable="sim_node", name="csbl_sim", output="screen",
               parameters=[params, {"seed": lc("seed"), "fator_tempo": lc("fator_tempo"),
                                    "duracao_s": lc("duracao_s"), "mapa_dir": lc("mapa_dir")}])
    est = Node(package="csbl_ros", executable="csbl_node", name="csbl_estimador", output="screen",
               parameters=[params, {"mapa_dir": lc("mapa_dir"), "qhat_arquivo": lc("qhat_arquivo"),
                                    "n_reloc": lc("n_reloc"), "raio_max_rastreio": lc("raio_max_rastreio")}])
    ava = Node(package="csbl_ros", executable="avaliador_node", name="csbl_avaliador", output="screen",
               parameters=[params, {"saida_dir": lc("saida_dir")}])
    rviz = Node(package="rviz2", executable="rviz2", name="rviz2", arguments=["-d", rviz_cfg],
                condition=IfCondition(lc("rviz")))
    rosbridge = Node(package="rosbridge_server", executable="rosbridge_websocket", name="rosbridge_websocket",
                     output="screen", parameters=[{"port": 9090}], condition=IfCondition(lc("rosbridge")))
    encerrar = RegisterEventHandler(
        OnProcessExit(
            target_action=sim,
            on_exit=[EmitEvent(event=Shutdown(reason="fim do voo no sim_node"))],
        )
    )
    return LaunchDescription(args + [sim, est, ava, rviz, rosbridge, encerrar])
