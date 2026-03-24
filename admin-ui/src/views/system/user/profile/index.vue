<template>
  <div class="app-container">
    <el-row :gutter="20">
      <el-col :span="6" :xs="24">
        <el-card class="box-card">
          <template #header>
            <div class="clearfix">
              <span>个人信息</span>
            </div>
          </template>
          <div>
            <div class="text-center">
              <userAvatar />
            </div>
            <ul class="list-group list-group-striped">
              <li class="list-group-item">
                <svg-icon icon-class="user" />用户名
                <div class="pull-right">{{ state.user.username }}</div>
              </li>
              <li class="list-group-item">
                <svg-icon icon-class="phone" />手机号
                <div class="pull-right">{{ state.user.phone || '未填写' }}</div>
              </li>
              <li class="list-group-item">
                <svg-icon icon-class="email" />邮箱
                <div class="pull-right">{{ state.user.email || '未填写' }}</div>
              </li>
              <li class="list-group-item">
                <svg-icon icon-class="date" />创建日期
                <div class="pull-right">{{ state.user.create_time }}</div>
              </li>
            </ul>
          </div>
        </el-card>
      </el-col>

      <el-col :span="18" :xs="24">
        <el-card>
          <template #header>
            <div class="clearfix">
              <span>基本资料</span>
            </div>
          </template>

          <el-tabs v-model="activeTab">
            <el-tab-pane label="基本资料" name="userinfo">
              <userInfo :user="state.user" :isTeacher="isTeacher" />
            </el-tab-pane>

            <el-tab-pane label="修改密码" name="resetPwd">
              <resetPwd :isTeacher="isTeacher" />
            </el-tab-pane>

            <el-tab-pane v-if="isTeacher" label="任教资质" name="qualification">
              <teacherQualification :loading="teacherProfileLoading" :qualification="teacherProfile.qualification" />
            </el-tab-pane>

            <el-tab-pane v-if="isTeacher" label="授课历史" name="history">
              <teachingHistory :loading="teacherProfileLoading" :history="teacherProfile.history" />
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup name="Profile">
import { computed, reactive, ref } from "vue";

import userAvatar from "./userAvatar";
import userInfo from "./userInfo";
import resetPwd from "./resetPwd";
import teacherQualification from "./teacherQualification.vue";
import teachingHistory from "./teachingHistory.vue";

import { getUserProfile } from "@/api/system/user";
import { getTeacherProfile as getTeacherDetailProfile } from "@/api/teaching/teacher";
import useUserStore from "@/store/modules/user";

const userStore = useUserStore();

const activeTab = ref("userinfo");
const teacherProfileLoading = ref(false);

const state = reactive({
  user: {},
  roleGroup: {},
  postGroup: {},
});

const teacherProfile = reactive({
  qualification: {},
  history: [],
});

const isTeacher = computed(
  () => userStore.roles.includes("mockTeacher") || state.user?.userType === "01"
);

function getTeacherExtra() {
  if (!isTeacher.value) {
    teacherProfile.qualification = {};
    teacherProfile.history = [];
    return Promise.resolve();
  }

  teacherProfileLoading.value = true;
  return getTeacherDetailProfile()
    .then((response) => {
      teacherProfile.qualification = response.data?.qualification || {};
      teacherProfile.history = response.data?.history || [];
    })
    .finally(() => {
      teacherProfileLoading.value = false;
    });
}

function getUser() {
  getUserProfile()
    .then((response) => {
      state.user = response.data.user || {};
      state.roleGroup = response.roleGroup || {};
      state.postGroup = response.postGroup || {};
    })
    .finally(() => {
      getTeacherExtra();
    });
}

getUser();
</script>
