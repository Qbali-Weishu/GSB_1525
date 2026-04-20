import re
from typing import Dict, Tuple, Optional


class Desensitizer:
    """数据脱敏工具类"""

    @staticmethod
    def desensitize_bank_account(account: str) -> str:
        """
        银行账号脱敏：仅保留后4位
        例如：6222021234567890 -> ************7890
        """
        if account is None:
            return ''
        if not account:
            return ''
        
        account = str(account).strip()
        if len(account) <= 4:
            return account
        
        return '*' * (len(account) - 4) + account[-4:]

    @staticmethod
    def desensitize_phone(phone: str) -> str:
        """
        手机号脱敏：中间4位掩码
        例如：13812345678 -> 138****5678
        """
        if not phone:
            return phone
        
        phone = str(phone).strip()
        if len(phone) != 11:
            return phone
        
        return phone[:3] + '****' + phone[7:]

    @staticmethod
    def desensitize_id_card(id_card: str) -> str:
        """
        身份证号脱敏：出生日期掩码
        例如：110101199001011234 -> 110101********1234
        """
        if not id_card:
            return id_card
        
        id_card = str(id_card).strip()
        if len(id_card) == 18:
            return id_card[:6] + '********' + id_card[14:]
        elif len(id_card) == 15:
            return id_card[:6] + '******' + id_card[12:]
        else:
            return id_card

    @staticmethod
    def desensitize_name(name: str) -> str:
        """
        客户名称脱敏：仅保留首尾字符
        例如：张三丰 -> 张*丰，李四 -> 李*，欧阳铁柱 -> 欧**柱
        """
        if not name:
            return name
        
        name = str(name).strip()
        if len(name) <= 1:
            return name
        elif len(name) == 2:
            return name[0] + '*'
        else:
            return name[0] + '*' * (len(name) - 2) + name[-1]

    @staticmethod
    def desensitize_address(address: str) -> str:
        """
        详细地址脱敏：保留省市区，掩码详细门牌号
        例如：北京市朝阳区建国路88号 -> 北京市朝阳区***
        """
        if address is None:
            return ''
        if not address:
            return ''
        
        address = str(address).strip()
        
        pattern = r'(?:.+?(?:省|市|区|县))+'
        matches = list(re.finditer(pattern, address))
        
        if matches:
            last_match = matches[-1]
            prefix = address[:last_match.end()]
            return prefix + '***'
        else:
            if len(address) > 6:
                return address[:6] + '***'
            return address

    @classmethod
    def desensitize_field(cls, field_type: str, value: str) -> Tuple[str, Optional[Dict]]:
        """
        根据字段类型进行脱敏
        
        Args:
            field_type: 字段类型（bank_account, phone, id_card, name, address）
            value: 原始值
        
        Returns:
            Tuple[脱敏后的值, 映射信息字典（用于还原）]
        """
        if value is None or value == '':
            return '', None
        
        original_value = str(value).strip()
        mapping = {'original': original_value, 'type': field_type}
        
        desensitize_methods = {
            'bank_account': cls.desensitize_bank_account,
            'phone': cls.desensitize_phone,
            'id_card': cls.desensitize_id_card,
            'name': cls.desensitize_name,
            'address': cls.desensitize_address,
        }
        
        method = desensitize_methods.get(field_type)
        if method:
            desensitized = method(original_value)
            mapping['desensitized'] = desensitized
            return desensitized, mapping
        else:
            return original_value, mapping

    @classmethod
    def restore_field(cls, mapping: Dict) -> str:
        """
        根据映射信息还原原始值
        
        Args:
            mapping: 映射信息字典
        
        Returns:
            原始值
        """
        return mapping.get('original', '')
