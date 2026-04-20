import json
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime


class MappingManager:
    """映射管理类，用于生成和管理脱敏映射文件"""

    def __init__(self):
        self.mappings: Dict[str, Any] = {
            'version': '1.0',
            'created_at': datetime.now().isoformat(),
            'files': {}
        }

    def add_file_mapping(
        self,
        file_name: str,
        file_path: str,
        columns: List[str],
        sensitive_columns: Dict[str, str]
    ) -> None:
        """
        添加文件映射信息
        
        Args:
            file_name: 文件名
            file_path: 文件路径
            columns: 所有列名列表
            sensitive_columns: 敏感字段映射 {列名: 字段类型}
        """
        self.mappings['files'][file_name] = {
            'file_path': file_path,
            'columns': columns,
            'sensitive_columns': sensitive_columns,
            'sheets': {}
        }

    def add_sheet_mapping(
        self,
        file_name: str,
        sheet_name: str,
        row_mappings: List[Dict[str, Any]]
    ) -> None:
        """
        添加工作表映射信息
        
        Args:
            file_name: 文件名
            sheet_name: 工作表名
            row_mappings: 行映射列表，每个元素是 {行号: {列名: {original: ..., desensitized: ..., type: ...}}}
        """
        if file_name not in self.mappings['files']:
            raise ValueError(f"文件 {file_name} 未在映射中注册")

        self.mappings['files'][file_name]['sheets'][sheet_name] = {
            'rows': row_mappings
        }

    def add_field_mapping(
        self,
        file_name: str,
        sheet_name: str,
        row_index: int,
        column_name: str,
        original_value: str,
        desensitized_value: str,
        field_type: str
    ) -> None:
        """
        添加单个字段的映射
        
        Args:
            file_name: 文件名
            sheet_name: 工作表名
            row_index: 行索引
            column_name: 列名
            original_value: 原始值
            desensitized_value: 脱敏后的值
            field_type: 字段类型
        """
        if file_name not in self.mappings['files']:
            raise ValueError(f"文件 {file_name} 未在映射中注册")

        if sheet_name not in self.mappings['files'][file_name]['sheets']:
            self.mappings['files'][file_name]['sheets'][sheet_name] = {'rows': []}

        rows = self.mappings['files'][file_name]['sheets'][sheet_name]['rows']
        
        while len(rows) <= row_index:
            rows.append({})

        rows[row_index][column_name] = {
            'original': original_value,
            'desensitized': desensitized_value,
            'type': field_type
        }

    def get_original_value(
        self,
        file_name: str,
        sheet_name: str,
        row_index: int,
        column_name: str
    ) -> Optional[str]:
        """
        根据映射获取原始值
        
        Args:
            file_name: 文件名
            sheet_name: 工作表名
            row_index: 行索引
            column_name: 列名
        
        Returns:
            原始值，如果不存在则返回None
        """
        try:
            return (self.mappings['files']
                    [file_name]['sheets']
                    [sheet_name]['rows']
                    [row_index][column_name]['original'])
        except (KeyError, IndexError):
            return None

    def get_sensitive_columns(self, file_name: str) -> Dict[str, str]:
        """
        获取文件的敏感字段映射
        
        Args:
            file_name: 文件名
        
        Returns:
            敏感字段映射 {列名: 字段类型}
        """
        if file_name not in self.mappings['files']:
            return {}
        return self.mappings['files'][file_name].get('sensitive_columns', {})

    def save_to_file(self, output_path: str) -> None:
        """
        保存映射到JSON文件
        
        Args:
            output_path: 输出文件路径
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.mappings, f, ensure_ascii=False, indent=2)

    @classmethod
    def load_from_file(cls, input_path: str) -> 'MappingManager':
        """
        从JSON文件加载映射
        
        Args:
            input_path: 输入文件路径
        
        Returns:
            MappingManager实例
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        manager = cls()
        manager.mappings = data
        return manager

    def get_file_names(self) -> List[str]:
        """获取所有文件名"""
        return list(self.mappings.get('files', {}).keys())

    def get_sheet_names(self, file_name: str) -> List[str]:
        """获取指定文件的所有工作表名"""
        if file_name not in self.mappings.get('files', {}):
            return []
        return list(self.mappings['files'][file_name].get('sheets', {}).keys())

    def get_row_count(self, file_name: str, sheet_name: str) -> int:
        """获取指定工作表的行数"""
        try:
            return len(self.mappings['files'][file_name]['sheets'][sheet_name]['rows'])
        except KeyError:
            return 0
