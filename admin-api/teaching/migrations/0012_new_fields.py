from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('teaching', '0011_materiallog'),
        ('web', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='teachingtask',
            name='confirmed',
            field=models.BooleanField(default=False, help_text='教师是否确认教学任务', verbose_name='教师是否确认'),
        ),
        migrations.AddField(
            model_name='teachingnotice',
            name='expire_time',
            field=models.DateTimeField(blank=True, help_text='过期时间(空=永不过期)', null=True, verbose_name='过期时间'),
        ),
        migrations.AddField(
            model_name='homework',
            name='is_excellent',
            field=models.BooleanField(default=False, help_text='是否发布优秀作业示例', verbose_name='是否发布优秀示例'),
        ),
        migrations.AddField(
            model_name='homeworksubmission',
            name='is_excellent',
            field=models.BooleanField(default=False, help_text='是否被标记为优秀示例', verbose_name='是否优秀示例'),
        ),
        migrations.AddField(
            model_name='studentanalysis',
            name='advice',
            field=models.TextField(blank=True, default='', help_text='个性化辅导建议文本', verbose_name='辅导建议'),
        ),
        migrations.AddField(
            model_name='courseadjustment',
            name='type',
            field=models.CharField(default='1', help_text='1调课 2代课', max_length=4, verbose_name='申请类型'),
        ),
        migrations.AddField(
            model_name='courseadjustment',
            name='substitute_teacher',
            field=models.ForeignKey(
                blank=True, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='substitute_adjustments',
                to='web.systemuser',
                verbose_name='代课教师',
                help_text='代课教师(type=2时填写)',
                limit_choices_to={'userType': '01'},
            ),
        ),
    ]
