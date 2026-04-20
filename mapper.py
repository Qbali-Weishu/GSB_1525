import json
import hashlib
from typing import Dict, List, Any, Optional, Set
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import logging

from desensitizer import FieldMapping, Desensitizer


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MappingManager:
    """
    映射管理类 - 优化版
    按值存储映射（去重），不按行号，支持数据修改后的还原
    """

    def __init__(self):
        self._global_mappings: Dict[str, FieldMapping] = {}
        self._reverse_index: Dict[str, List[str]] = defaultdict(list)
        self._file_info: Dict[str, Dict] = {}
        self._column_mappings: Dict[str, Dict[str, str]] = {}
        self._created_at = datetime.now().isoformat()
        self._errors: List[Dict] = []
        self._warnings: List[Dict] = []
        self._conflicts: Dict[str, List[str]] = {}

    def register_file(
        self,
        file_name: str,
        file_path: str,
        columns: List[str],
        sensitive_columns: Dict[str, str]
    ) -> None:
        """
        注册文件信息
        
        Args:
            file_name: 文件名
            file_path: 文件路径
            columns: 所有列名列表
            sensitive_columns: 敏感字段映射 {列名: 字段类型}
        """
        self._file_info[file_name] = {
            'file_path': file_path,
            'columns': columns,
            'sensitive_columns': sensitive_columns,
            'processed_at': datetime.now().isoformat()
        }
        self._column_mappings[file_name] = sensitive_columns
        logger.info(f"注册文件: {file_name}, 敏感字段: {list(sensitive_columns.keys())}")

    def add_mapping(self, mapping: FieldMapping) -> None:
        """
        添加字段映射（自动去重，检测冲突）
        
        Args:
            mapping: FieldMapping对象
        """
        if mapping.hash_key not in self._global_mappings:
            self._global_mappings[mapping.hash_key] = mapping
            
            reverse_key = f"{mapping.desensitized}|{mapping.field_type}"
            if reverse_key in self._reverse_index:
                if mapping.original not in self._reverse_index[reverse_key]:
                    self._reverse_index[reverse_key].append(mapping.original)
                    if len(self._reverse_index[reverse_key]) > 1:
                        self._conflicts[reverse_key] = self._reverse_index[reverse_key].copy()
                        self._add_warning(
                            f"检测到冲突：多个原始值脱敏后相同",
                            {
                                'desensitized': mapping.desensitized,
                                'field_type': mapping.field_type,
                                'originals': self._reverse_index[reverse_key]
                            }
                        )
            else:
                self._reverse_index[reverse_key] = [mapping.original]

    def add_mappings_batch(self, mappings: List[FieldMapping]) -> None:
        """
        批量添加映射
        
        Args:
            mappings: FieldMapping对象列表
        """
        for mapping in mappings:
            if mapping:
                self.add_mapping(mapping)

    def get_original_value(
        self,
        desensitized_value: str,
        field_type: Optional[str] = None
    ) -> Optional[str]:
        """
        根据脱敏后的值查找原始值
        注意：可能存在冲突（不同原始值脱敏后相同），这种情况返回第一个匹配
        
        Args:
            desensitized_value: 脱敏后的值
            field_type: 字段类型（可选，用于缩小范围）
        
        Returns:
            原始值，如果找不到返回None
        """
        if field_type:
            reverse_key = f"{desensitized_value}|{field_type}"
            if reverse_key in self._reverse_index:
                originals = self._reverse_index[reverse_key]
                if len(originals) > 1:
                    self._add_warning(
                        f"发现多个原始值对应同一个脱敏值: {desensitized_value}",
                        {'candidates': originals, 'field_type': field_type}
                    )
                return originals[0]
            return None
        
        candidates = []
        for key, originals in self._reverse_index.items():
            if key.startswith(f"{desensitized_value}|"):
                candidates.extend(originals)
        
        if len(candidates) == 0:
            return None
        elif len(candidates) > 1:
            self._add_warning(
                f"发现多个原始值对应同一个脱敏值: {desensitized_value}",
                {'candidates': candidates}
            )
        
        return candidates[0]

    def get_all_original_values(
        self,
        desensitized_value: str,
        field_type: Optional[str] = None
    ) -> List[str]:
        """
        获取所有匹配的原始值（用于处理冲突）
        
        Args:
            desensitized_value: 脱敏后的值
            field_type: 字段类型（可选）
        
        Returns:
            所有匹配的原始值列表
        """
        if field_type:
            reverse_key = f"{desensitized_value}|{field_type}"
            return self._reverse_index.get(reverse_key, [])
        
        results = []
        for key, originals in self._reverse_index.items():
            if key.startswith(f"{desensitized_value}|"):
                results.extend(originals)
        return results

    def has_conflicts(self) -> bool:
        """检查是否存在冲突"""
        return len(self._conflicts) > 0

    def get_conflicts(self) -> Dict[str, List[str]]:
        """获取所有冲突"""
        return self._conflicts.copy()

    def get_mapping_by_hash(self, hash_key: str) -> Optional[FieldMapping]:
        """
        根据哈希键获取映射
        
        Args:
            hash_key: 哈希键
        
        Returns:
            FieldMapping对象或None
        """
        return self._global_mappings.get(hash_key)

    def get_mapping_by_original(
        self,
        original_value: str,
        field_type: str
    ) -> Optional[FieldMapping]:
        """
        根据原始值和字段类型获取映射
        
        Args:
            original_value: 原始值
            field_type: 字段类型
        
        Returns:
            FieldMapping对象或None
        """
        temp = FieldMapping(
            original=original_value,
            desensitized='',
            field_type=field_type
        )
        return self._global_mappings.get(temp.hash_key)

    def get_sensitive_columns(self, file_name: str) -> Dict[str, str]:
        """
        获取指定文件的敏感字段映射
        
        Args:
            file_name: 文件名
        
        Returns:
            {列名: 字段类型}
        """
        return self._column_mappings.get(file_name, {})

    def get_file_names(self) -> List[str]:
        """获取所有注册的文件名"""
        return list(self._file_info.keys())

    def get_all_mappings(self) -> Dict[str, Dict[str, str]]:
        """
        获取所有映射（按字段类型分组）
        
        Returns:
            {field_type: {original: desensitized}}
        """
        result = defaultdict(dict)
        for mapping in self._global_mappings.values():
            result[mapping.field_type][mapping.original] = mapping.desensitized
        return dict(result)

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        field_type_counts = defaultdict(int)
        for mapping in self._global_mappings.values():
            field_type_counts[mapping.field_type] += 1
        
        return {
            'total_mappings': len(self._global_mappings),
            'files_count': len(self._file_info),
            'field_type_distribution': dict(field_type_counts),
            'errors_count': len(self._errors),
            'warnings_count': len(self._warnings),
            'created_at': self._created_at
        }

    def _add_error(self, message: str, details: Optional[Dict] = None) -> None:
        """添加错误记录"""
        error = {
            'timestamp': datetime.now().isoformat(),
            'message': message,
            'details': details or {}
        }
        self._errors.append(error)
        logger.error(f"{message}")

    def _add_warning(self, message: str, details: Optional[Dict] = None) -> None:
        """添加警告记录"""
        warning = {
            'timestamp': datetime.now().isoformat(),
            'message': message,
            'details': details or {}
        }
        self._warnings.append(warning)
        logger.warning(f"{message}")

    def get_errors(self) -> List[Dict]:
        """获取所有错误"""
        return self._errors.copy()

    def get_warnings(self) -> List[Dict]:
        """获取所有警告"""
        return self._warnings.copy()

    def clear(self) -> None:
        """清空所有数据"""
        self._global_mappings.clear()
        self._file_info.clear()
        self._column_mappings.clear()
        self._errors.clear()
        self._warnings.clear()

    def save_to_file(self, output_path: str, include_stats: bool = True) -> None:
        """
        保存映射到JSON文件
        
        Args:
            output_path: 输出文件路径
            include_stats: 是否包含统计信息
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        mappings_list = [
            {
                'hash_key': m.hash_key,
                'original': m.original,
                'desensitized': m.desensitized,
                'field_type': m.field_type
            }
            for m in self._global_mappings.values()
        ]
        
        data = {
            'version': '2.1',
            'created_at': self._created_at,
            'saved_at': datetime.now().isoformat(),
            'files': self._file_info,
            'column_mappings': self._column_mappings,
            'mappings': mappings_list,
            'errors': self._errors,
            'warnings': self._warnings,
            'conflicts': self._conflicts
        }
        
        if include_stats:
            data['stats'] = self.get_stats()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"映射文件已保存到: {output_path}")
        logger.info(f"映射数量: {len(mappings_list)}, 文件数: {len(self._file_info)}")
        if self._conflicts:
            logger.warning(f"警告：检测到 {len(self._conflicts)} 个冲突！")

    @classmethod
    def load_from_file(cls, input_path: str) -> 'MappingManager':
        """
        从JSON文件加载映射（支持旧版格式兼容）
        
        Args:
            input_path: 输入文件路径
        
        Returns:
            MappingManager实例
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        manager = cls()
        manager._created_at = data.get('created_at', datetime.now().isoformat())
        manager._file_info = data.get('files', {})
        manager._column_mappings = data.get('column_mappings', {})
        manager._errors = data.get('errors', [])
        manager._warnings = data.get('warnings', [])
        manager._conflicts = data.get('conflicts', {})
        
        version = data.get('version', '1.0')
        
        if version == '1.0':
            logger.info(f"检测到旧版映射文件格式 (version 1.0)，正在转换...")
            if 'mappings' in data:
                for file_name, file_mappings in data['mappings'].items():
                    if isinstance(file_mappings, dict):
                        for col_name, col_data in file_mappings.items():
                            if isinstance(col_data, dict) and 'mappings' in col_data:
                                for m_data in col_data['mappings']:
                                    if isinstance(m_data, dict):
                                        mapping = FieldMapping(
                                            original=m_data.get('original', ''),
                                            desensitized=m_data.get('desensitized', ''),
                                            field_type=col_data.get('field_type', 'unknown'),
                                            hash_key=m_data.get('hash_key', '')
                                        )
                                        manager.add_mapping(mapping)
            logger.info(f"旧版映射文件转换完成")
        else:
            for m_data in data.get('mappings', []):
                mapping = FieldMapping(
                    original=m_data['original'],
                    desensitized=m_data['desensitized'],
                    field_type=m_data['field_type'],
                    hash_key=m_data.get('hash_key', '')
                )
                manager._global_mappings[mapping.hash_key] = mapping
                
                reverse_key = f"{mapping.desensitized}|{mapping.field_type}"
                if mapping.original not in manager._reverse_index[reverse_key]:
                    manager._reverse_index[reverse_key].append(mapping.original)
        
        logger.info(f"从文件加载映射: {input_path}")
        logger.info(f"加载映射数量: {len(manager._global_mappings)}")
        
        return manager

    def restore_series(
        self,
        series: Any,
        field_type: str,
        warn_on_missing: bool = True
    ) -> Any:
        """
        还原整个Series（pandas Series）
        
        Args:
            series: pandas Series
            field_type: 字段类型
            warn_on_missing: 找不到映射时是否警告
        
        Returns:
            还原后的Series
        """
        import pandas as pd
        
        def restore_value(val):
            if pd.isna(val) or val == '':
                return val
            original = self.get_original_value(str(val), field_type)
            if original is None:
                if warn_on_missing:
                    self._add_warning(
                        f"找不到映射，无法还原: {val}",
                        {'field_type': field_type}
                    )
                return val
            return original
        
        return series.apply(restore_value)

    def merge(self, other: 'MappingManager') -> None:
        """
        合并另一个MappingManager的映射
        
        Args:
            other: 另一个MappingManager实例
        """
        for hash_key, mapping in other._global_mappings.items():
            if hash_key not in self._global_mappings:
                self._global_mappings[hash_key] = mapping
        
        for file_name, info in other._file_info.items():
            if file_name not in self._file_info:
                self._file_info[file_name] = info
        
        for file_name, cols in other._column_mappings.items():
            if file_name not in self._column_mappings:
                self._column_mappings[file_name] = cols
            else:
                self._column_mappings[file_name].update(cols)
        
        self._errors.extend(other._errors)
        self._warnings.extend(other._warnings)
