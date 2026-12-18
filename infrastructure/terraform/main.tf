provider "aws" {
  region = var.aws_region
}

# ── VPC & Subnets ──────────────────────────────────────────────────────────────
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.0.0"

  name = "sha-v2-vpc"
  cidr = "10.0.0.0/16"

  azs             = ["${var.aws_region}a", "${var.aws_region}b"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24"]

  enable_nat_gateway = true
  single_nat_gateway = true
}

# ── EKS Cluster ────────────────────────────────────────────────────────────────
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "19.15.3"

  cluster_name    = "sha-v2-cluster"
  cluster_version = "1.27"

  vpc_id                   = module.vpc.vpc_id
  subnet_ids               = module.vpc.private_subnets
  cluster_endpoint_public_access = true

  eks_managed_node_groups = {
    # Lightweight nodes for API and default Celery workers
    api_workers = {
      min_size     = 2
      max_size     = 10
      desired_size = 2
      instance_types = ["t3.medium"]
    }
    # Heavy memory nodes for headless Playwright execution
    browser_workers = {
      min_size     = 1
      max_size     = 5
      desired_size = 1
      instance_types = ["t3.xlarge"]
      labels = {
        role = "browser-worker"
      }
    }
  }
}

# ── RDS PostgreSQL ─────────────────────────────────────────────────────────────
module "db" {
  source  = "terraform-aws-modules/rds/aws"
  version = "6.1.0"

  identifier = "sha-v2-postgres"
  engine     = "postgres"
  engine_version = "15.3"
  instance_class = "db.t3.medium"
  allocated_storage = 20

  db_name  = "sha_prod"
  username = "sha_admin"
  port     = 5432

  multi_az               = true
  subnet_ids             = module.vpc.private_subnets
  vpc_security_group_ids = [aws_security_group.db_sg.id]

  backup_retention_period = 7
  storage_encrypted       = true
}

resource "aws_security_group" "db_sg" {
  name        = "sha_db_sg"
  vpc_id      = module.vpc.vpc_id
  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = module.vpc.private_subnets_cidr_blocks
  }
}

# ── ElastiCache Redis ──────────────────────────────────────────────────────────
resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "sha-v2-redis"
  engine               = "redis"
  node_type            = "cache.t3.micro"
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  engine_version       = "7.0"
  port                 = 6379
  subnet_group_name    = aws_elasticache_subnet_group.redis_subnet.name
  security_group_ids   = [aws_security_group.redis_sg.id]
}

resource "aws_elasticache_subnet_group" "redis_subnet" {
  name       = "sha-redis-subnet"
  subnet_ids = module.vpc.private_subnets
}

resource "aws_security_group" "redis_sg" {
  name        = "sha_redis_sg"
  vpc_id      = module.vpc.vpc_id
  ingress {
    from_port   = 6379
    to_port     = 6379
    protocol    = "tcp"
    cidr_blocks = module.vpc.private_subnets_cidr_blocks
  }
}

# ── ECR Repositories ───────────────────────────────────────────────────────────
resource "aws_ecr_repository" "api" {
  name = "sha-api"
}
resource "aws_ecr_repository" "worker" {
  name = "sha-worker"
}
resource "aws_ecr_repository" "browser_worker" {
  name = "sha-browser-worker"
}

# ── S3 Artifact Bucket (ML Models) ──────────────────────────────────────────────
resource "aws_s3_bucket" "ml_models" {
  bucket = "sha-v2-ml-models-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_versioning" "ml_models_versioning" {
  bucket = aws_s3_bucket.ml_models.id
  versioning_configuration {
    status = "Enabled"
  }
}

data "aws_caller_identity" "current" {}
