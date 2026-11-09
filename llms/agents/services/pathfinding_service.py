# agents/services/pathfinding_service.py
from collections import deque
from typing import List, Tuple, Dict, Set, Optional

class PathfindingService:
    """BFS 路径规划服务"""
    
    def __init__(self, walls: List[Dict]):
        self.obstacle_set = self._build_obstacle_set(walls)
        print(f"🗺️ 障碍物数量: {len(self.obstacle_set)}")
    
    def _build_obstacle_set(self, walls: List[Dict]) -> Set[Tuple[int, int]]:
        """构建障碍物坐标集合"""
        obstacles = set()
        for wall in walls:
            x_min = int(wall['x'])
            x_max = int(wall['x'] + wall['width'])
            y_min = int(wall['y'])
            y_max = int(wall['y'] + wall['height'])
            for x in range(x_min, x_max):
                for y in range(y_min, y_max):
                    obstacles.add((x, y))
        return obstacles
    
    def _get_direction(self, from_x: int, from_y: int, to_x: int, to_y: int) -> str:
        """根据两点计算方向"""
        if to_x > from_x:
            return 'right'
        elif to_x < from_x:
            return 'left'
        elif to_y > from_y:
            return 'up'
        elif to_y < from_y:
            return 'down'
        return 'down'
    
    def print_full_map(self, start_x=None, start_y=None, target_x=None, target_y=None):
        """打印完整地图障碍物分布"""
        print("\n========== 完整地图障碍物分布 ==========")
        for y in range(-20, 30):
            line = ""
            for x in range(-65, 80):
                if (x, y) in self.obstacle_set:
                    line += "█"
                else:
                    line += "·"
                # 标记起点和终点
                if start_x is not None and start_y is not None:
                    if x == start_x and y == start_y:
                        line = line[:-1] + "S"
                if target_x is not None and target_y is not None:
                    if x == target_x and y == target_y:
                        line = line[:-1] + "T"
            print(f"{y:2d}: {line}")
        print("========================================\n")

    def print_map_to_file(self, filename="map.txt", start_x=None, start_y=None, target_x=None, target_y=None):
        """将地图输出到文件，无宽度限制"""
        if not self.obstacle_set:
            return
        
        xs = [p[0] for p in self.obstacle_set]
        ys = [p[1] for p in self.obstacle_set]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        
        # 扩展一点边界
        x_min -= 5
        x_max += 5
        y_min -= 5
        y_max += 5
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(f"地图范围: X({x_min}~{x_max}), Y({y_min}~{y_max})\n\n")
            for y in range(y_max, y_min - 1, -1):  # 从上到下打印
                line = f"{y:3d}: "
                for x in range(x_min, x_max + 1):
                    if (x, y) in self.obstacle_set:
                        line += "■"
                    elif start_x is not None and start_y is not None and x == start_x and y == start_y:
                        line += "S"
                    elif target_x is not None and target_y is not None and x == target_x and y == target_y:
                        line += "T"
                    else:
                        line += "□"
                f.write(line + "\n")
        
        print(f"地图已保存到 {filename}")

    def find_path(self, start_x: int, start_y: int, target_x: int, target_y: int,
                  max_steps: int = 2000) -> Optional[List[Dict]]:
        """BFS 寻路，返回路径点列表"""
        self.print_map_to_file("map_debug.txt",start_x, start_y, target_x, target_y)
        print(f"🔍 BFS 寻路: ({start_x},{start_y}) -> ({target_x},{target_y})")
        # 检查起点和终点是否在障碍物中
        if (start_x, start_y) in self.obstacle_set:
            print(f"⚠️ 起点 ({start_x}, {start_y}) 在障碍物中")
            return None
        if (target_x, target_y) in self.obstacle_set:
            print(f"⚠️ 终点 ({target_x}, {target_y}) 在障碍物中")
            return None
        # 如果起点就是终点
        if start_x == target_x and start_y == target_y:
            return []
        # BFS 队列
        queue = deque()
        queue.append((start_x, start_y, []))  # (x, y, path)
        
        # 记录已访问的节点
        visited = set()
        visited.add((start_x, start_y))
        
        # 四方向移动
        directions = [(0, 1, 'up'), (0, -1, 'down'), (-1, 0, 'left'), (1, 0, 'right')]
        
        steps = 0
        while queue and steps < max_steps:
            steps += 1
            x, y, path = queue.popleft()
            
            for dx, dy, dir_name in directions:
                new_x, new_y = x + dx, y + dy
                new_pos = (new_x, new_y)
                
                # 检查是否在障碍物中
                if new_pos in self.obstacle_set:
                    continue
                
                # 检查是否已访问
                if new_pos in visited:
                    continue
                
                visited.add(new_pos)
                new_path = path + [{'x': new_x, 'y': new_y, 'direction': dir_name}]
                
                # 到达目标
                if new_x == target_x and new_y == target_y:
                    print(f"✅ BFS 找到路径，共 {len(new_path)} 个路点，探索了 {len(visited)} 个节点")
                    return new_path
                
                queue.append((new_x, new_y, new_path))
        
        print(f"⚠️ 无法找到路径，探索了 {len(visited)} 个节点")
        if self.obstacle_set:
            xs = [p[0] for p in self.obstacle_set]
            ys = [p[1] for p in self.obstacle_set]
            print(f"障碍物范围: X({min(xs)}~{max(xs)}), Y({min(ys)}~{max(ys)})")
        return None
    
    def simplify_path(self, path: List[Dict]) -> List[Dict]:
        """简化路径，移除冗余的直线点"""
        if not path or len(path) < 3:
            return path
        
        simplified = [path[0]]
        
        for i in range(1, len(path) - 1):
            prev_dir = simplified[-1]['direction']
            curr_dir = path[i]['direction']
            next_dir = path[i + 1]['direction']
            
            # 只有方向变化时才保留当前点
            if curr_dir != prev_dir or curr_dir != next_dir:
                simplified.append(path[i])
        
        simplified.append(path[-1])
        
        if len(path) != len(simplified):
            print(f"路径简化: {len(path)} -> {len(simplified)} 个路点")
        
        return simplified