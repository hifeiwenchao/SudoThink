"""Daily view counts, grouped by Redis counter generation to allow cache resets."""
from tortoise import fields, models


class ArticleDailyViews(models.Model):
    id = fields.BigIntField(pk=True)
    article = fields.ForeignKeyField("models.Article", related_name="daily_views", on_delete=fields.CASCADE)
    day = fields.DateField(index=True)
    generation = fields.CharField(max_length=32)
    views = fields.BigIntField(default=0)

    class Meta:
        table = "article_daily_views"
        unique_together = (("article", "day", "generation"),)
