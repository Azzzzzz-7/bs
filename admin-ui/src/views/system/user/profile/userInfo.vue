<template>
   <el-form ref="userRef" :model="form" :rules="props.isTeacher ? {} : rules" label-width="80px">
      <el-form-item label="用户昵称" prop="nickName">
         <el-input v-model="form.nickName" maxlength="30" :disabled="props.isTeacher" />
      </el-form-item>
      <el-form-item label="手机号码" prop="phone">
         <el-input v-model="form.phone" maxlength="11" :disabled="props.isTeacher" />
      </el-form-item>
      <el-form-item label="邮箱" prop="email">
         <el-input v-model="form.email" maxlength="50" :disabled="props.isTeacher" />
      </el-form-item>

      <el-form-item v-if="!props.isTeacher">
      <el-button type="primary" @click="submit">保存</el-button>
      <el-button type="danger" @click="close">关闭</el-button>
      </el-form-item>
      <el-form-item v-else>
        <span style="color: #909399; font-size: 13px;">个人信息修改请联系管理员。</span>
      </el-form-item>
   </el-form>
</template>

<script setup>
import { updateUserProfile } from "@/api/system/user";

const props = defineProps({
  user: { type: Object },
  isTeacher: { type: Boolean, default: false }
});

const { proxy } = getCurrentInstance();

const form = ref({});
const rules = ref({
  nickName: [{ required: true, message: "用户昵称不能为空", trigger: "blur" }],
  email: [{ required: true, message: "邮箱地址不能为空", trigger: "blur" }, { type: "email", message: "请输入正确的邮箱地址", trigger: ["blur", "change"] }],
  phone: [{ required: true, message: "手机号码不能为空", trigger: "blur" }, { pattern: /^1[3|4|5|6|7|8|9][0-9]\d{8}$/, message: "请输入正确的手机号码", trigger: "blur" }],
});

function submit() {
  proxy.$refs.userRef.validate(valid => {
    if (valid) {
      updateUserProfile(form.value).then(response => {
        proxy.$modal.msgSuccess("修改成功");
        props.user.phone = form.value.phone;
        props.user.email = form.value.email;
      });
    }
  });
};

function close() {
  proxy.$tab.closePage();
};

watch(() => props.user, user => {
  if (user) {
    form.value = { nickName: user.nickName, phone: user.phone, email: user.email, sex: user.sex };
  }
},{ immediate: true });
</script>
