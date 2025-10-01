#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
from  typing import Any, List, Dict,Optional
from pydantic import BaseModel
from fastapi import APIRouter
from jinja2 import Template
from core.base_agent import BaseAgent
from models.doubao import DoubaoModel, logger


class SaveRequest(BaseModel):
    """
    表单信息识别与更新请求模型
    
    :param conversations: 聊天历史记录
    :param form: 当前表单状态
    """
    conversations: List[Dict[str, str]]
    form: Dict[str, Any] = {}


class SaveResponse(BaseModel):
    """
    表单信息识别与更新响应模型
    
    :param updated_form: 更新后的表单内容，如果无更新则为null
    :param success: 处理是否成功
    :param message: 处理结果消息
    """
    updated_form: Dict[str, Any] = {}
    success: bool
    message: str


class SaveAgent(BaseAgent):
    """表单信息识别与更新智能体"""
    
    def __init__(self):
        super().__init__(name="SaveAgent")
        self.name = "表单信息识别与更新智能体"
        self.description = "专门负责识别聊天记录中表单信息并更新表单的系统"
        self.doubao_client = DoubaoModel()
        # self._setup_routes()
    
    def _setup_routes(self) -> None:
        """设置路由"""
        router = APIRouter(prefix=f"/{self.__class__.__name__.lower().replace('agent', '')}")
        router.post("/save", response_model=SaveResponse)(self.save_route)
        self.router = router
    
    async def process(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        处理表单信息识别与更新
        
        :param data: 包含聊天历史和当前表单状态的数据
        :return: 处理结果
        """
        try:
            conversations = data.get("conversations", [])  # 原始类型是List[Dict]
            current_form = data.get("form", {})  # 原始类型是Dict

            # 转为JSON字符串，确保模板渲染后是合法格式（解决JSON解析错误的关键）
            conversations_str = json.dumps(conversations, ensure_ascii=False)
            current_form_str = json.dumps(current_form, ensure_ascii=False)
            
            # 构建提示词
            prompt = self._build_prompt(conversations_str, current_form_str)
            if not prompt:  # 增加空值判断，避免后续调用空提示词
                logger.warning("Prompt build failed, return original form")
                return {
                    "updated_form": current_form,  # 返回原始表单（字典类型）
                    "success": False,
                    "message": "构建提示词失败，无法更新表单"
                }

            # 调用大模型进行表单更新
            response = await self.doubao_client.generate_text(prompt)
            
            # 处理响应
            updated_form = self._process_response(response)
            
            logger.info(f"表单信息识别与更新完成，更新结果: {'有更新' if updated_form != 'null' else '无更新'}")
            
            return {
                "updated_form": updated_form if isinstance(updated_form, dict) else current_form,
                "success": True,
                "message": "表单信息识别与更新成功"
            }
            
        except Exception as e:
            logger.error(f"表单信息识别与更新失败: {str(e)}")
            return {
                "updated_form": None,
                "success": False,
                "message": f"表单信息识别与更新失败: {str(e)}"
            }
    
    def _build_prompt(self, conversations: str, current_form: str) ->  Optional[str]:
        """
        构建表单信息识别与更新提示词
        
        :param conversations: 聊天历史记录
        :param current_form: 当前表单状态
        :return: 构建的提示词
        """
        try:
            # 读取 prompt 模板文件
            import os
            current_dir = os.path.dirname(os.path.abspath(__file__))
            prompt_file = os.path.join(current_dir, "save.txt")
            
            with open(prompt_file, 'r', encoding='utf-8') as f:
                prompt_template = Template(f.read())
            
            # 替换模板中的占位符
            prompt = prompt_template.render(
                conversations=conversations,
                form=current_form
            )
            
            return prompt
            
        except Exception as e:
            logger.error(f"读取 save.txt 文件失败: {str(e)}")

    def _process_response(self, response: str) -> Dict[str, Any]:
        """
        处理模型响应
        
        :param response: 模型响应
        :return: 处理后的表单内容或null
        """
        # 清理响应
        cleaned_response = response.strip()
        
        # 如果响应为空或者明确是null，返回null
        if not cleaned_response or cleaned_response.lower() == "null":
            return  {}
        response = json.loads(cleaned_response)
        return  response
    
    async def save_route(self, request: SaveRequest) -> SaveResponse:
        """
        表单信息识别与更新接口
        
        :param request: 表单信息识别与更新请求
        :return: 表单信息识别与更新响应
        """
        try:
            result = await self.process({
                "conversations": request.conversations,
                "form": request.form
            })
            print(result["updated_form"])
            return SaveResponse(
                updated_form=result["updated_form"],
                success=result["success"],
                message=result["message"]
            )

        except Exception as e:
            error_msg = f"表单信息识别与更新接口调用失败: {str(e)}"
            logger.error(error_msg)
        return SaveResponse(
            updated_form={},  # 空字典符合模型要求
            success=False,
            message=error_msg  # 提前拼接错误信息，避免块外引用e
        )
        # 移除块外的return，避免多余代码（异常已在块内处理）